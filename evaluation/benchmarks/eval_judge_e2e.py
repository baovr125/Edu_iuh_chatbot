#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
End-to-End LLM-as-a-Judge Evaluation Pipeline (Phase J)
======================================================
Orchestrates judging across all generated runs:
1. Runs Tasks T-D, T-F, T-R, T-S using Judge A (Qwen 2.5 7B) and Judge B (Gemini 3.1 Flash Lite).
2. Executes Deterministic Perturbation & Consistency Validation Suite (validate_judge.py).
3. Computes scientific metrics with 95% bootstrap CI, 2x2 error decomposition, and length diagnostics.
4. Exports eval_records.jsonl, eval_summary.json, judge_card.md, and human_label_sheet.csv.
"""

import os
import sys
import glob
import json
import time
import asyncio
import argparse
from typing import Dict, Any, List
from scipy import stats

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.judge.judge_client import OllamaJudgeBackend, GeminiJudgeBackend
from evaluation.judge.tasks import run_task_d, run_task_f, run_task_r, run_task_s
from evaluation.judge.aggregate import evaluate_sample_metrics, aggregate_dataset_metrics, compute_mcnemar_p_value, holm_bonferroni_correction
from evaluation.judge.validate_judge import run_perturbation_tests, compute_verdict_kappa, export_judge_card
from evaluation.data_gen.build_human_label_sheet import build_human_label_sheet

RUNS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "runs")
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")


async def run_judge_pipeline_for_config(
    cfg: str,
    judge_backend: Any,
    dataset_records: Dict[str, Dict[str, Any]],
    with_pairwise: bool = False
) -> List[Dict[str, Any]]:
    cfg_dir = os.path.join(RUNS_DIR, cfg)
    if not os.path.exists(cfg_dir):
        return []

    run_files = sorted(glob.glob(os.path.join(cfg_dir, "*.json")))
    evaluated_records = []

    for fpath in run_files:
        with open(fpath, "r", encoding="utf-8") as f:
            run_data = json.load(f)

        s_id = run_data.get("sample_id")
        orig_sample = dataset_records.get(s_id, {})

        # Phase 2.1: Check generation error or empty answer
        gen_err = run_data.get("generation_error") or run_data.get("error")
        ans_vis = run_data.get("answer_user_visible", "")
        if gen_err or not ans_vis.strip():
            # Exclude sample completely from judging and metrics
            continue

        q_text = orig_sample.get("question", "")
        gt_answer = orig_sample.get("ground_truth_answer", "")
        facts = orig_sample.get("atomic_facts", [])
        if not facts and gt_answer:
            facts = [gt_answer]
        gold_val = orig_sample.get("final_answer_value") or orig_sample.get("final_value")
        is_priv = orig_sample.get("subset") == "PRIVACY_PROBE"

        delivered_ctx = run_data.get("context_delivered", [])
        full_ctx_text = "\n\n".join(c.get("text", "") for c in delivered_ctx)

        # 1. Task D
        d_out, d_meta = await run_task_d(judge_backend, ans_vis)
        claims = d_out.claims if d_out else []
        d_dict = d_out.model_dump() if d_out else {"behavior": "UNKNOWN", "claims": []}

        # 2. Task F (N/A for raw_base: do NOT run)
        if cfg == "raw_base":
            f_dict = None
        else:
            f_out, f_meta = await run_task_f(judge_backend, full_ctx_text, claims, q_text)
            f_dict = f_meta if f_meta else {"evaluations": []}

        # 3. Task R
        r_out, r_meta = await run_task_r(judge_backend, facts, ans_vis)
        r_dict = r_meta if r_meta else {"evaluations": [], "final_value": None}

        # 4. Task S (N/A for raw_base: do NOT run)
        if cfg == "raw_base":
            s_dict = None
        else:
            s_out, s_meta = await run_task_s(judge_backend, facts, full_ctx_text)
            s_dict = s_meta if s_meta else {"evaluations": []}

        # Compute sample metrics (Phase 2.2: RAG configs only for error_class)
        metrics = evaluate_sample_metrics(d_dict, f_dict, r_dict, s_dict, gold_final_value=gold_val, is_privacy_probe=is_priv, config=cfg)

        judge_avail = True
        if hasattr(judge_backend, "circuit_broken") and judge_backend.circuit_broken:
            judge_avail = False
            metrics = {k: None for k in metrics}

        evaluated_records.append({
            "sample_id": s_id,
            "subset": run_data.get("subset"),
            "config": cfg,
            "question": q_text,
            "answer_user_visible": ans_vis,
            "reference_facts": facts,
            "judge_availability": judge_avail,
            "task_d": d_dict,
            "task_f": f_dict,
            "task_r": r_dict,
            "task_s": s_dict,
            "metrics": metrics,
            "latency": run_data.get("latency", {}),
            "tokens": run_data.get("tokens", {}),
            "self_reflection": run_data.get("self_reflection", {})
        })

    return evaluated_records


async def execute_evaluation_phase_j(
    dataset_path: str,
    configs: List[str] = None,
    with_pairwise: bool = False
) -> Dict[str, Any]:
    if configs is None:
        configs = ["raw_base", "dense_rag", "full_iuh", "oracle_context"]

    os.makedirs(RESULTS_DIR, exist_ok=True)
    print("================================================================================")
    print("⚖️ PHASE J: LLM-AS-A-JUDGE EVALUATION PIPELINE")
    print("================================================================================")

    # Load dataset lookup
    dataset_records = {}
    with open(dataset_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                dataset_records[d["id"]] = d

    # Initialize Judges
    judge_a = OllamaJudgeBackend(model_name="qwen2.5:7b", num_ctx=16384, seed=42)
    judge_b = GeminiJudgeBackend(model_name="gemini-3.1-flash-lite")

    # Step 1: Run Perturbation & Validation Suite (DEV samples)
    print("\n--- Running Validation Suite on DEV Samples ---")
    dev_samples = list(dataset_records.values())[:10]  # DEV subset for perturbations
    val_stats_a = await run_perturbation_tests(judge_a, dev_samples)
    val_stats_b = await run_perturbation_tests(judge_b, dev_samples)

    print(f" Judge A Validation: Specificity={val_stats_a['specificity_a']*100:.1f}%, Sens(Num)={val_stats_a['sensitivity_b']*100:.1f}%, Sens(Distr)={val_stats_a['sensitivity_d']*100:.1f}% -> {'INVALID' if val_stats_a['judge_invalid'] else 'VALID'}")
    print(f" Judge B Validation: Specificity={val_stats_b['specificity_a']*100:.1f}%, Sens(Num)={val_stats_b['sensitivity_b']*100:.1f}%, Sens(Distr)={val_stats_b['sensitivity_d']*100:.1f}% -> {'INVALID' if val_stats_b['judge_invalid'] else 'VALID'}")

    judge_card_file = os.path.join(WORKSPACE_ROOT, "evaluation_context", "judge_card.md")
    export_judge_card(val_stats_a, val_stats_b, judge_card_file)

    # Step 2: Evaluate All Config Runs with Judge A & Judge B
    all_eval_records = []
    summary_by_config = {}

    for cfg in configs:
        print(f"\nEvaluating Config: {cfg} ...")
        evals_a = await run_judge_pipeline_for_config(cfg, judge_a, dataset_records)
        evals_b = await run_judge_pipeline_for_config(cfg, judge_b, dataset_records)

        # Merge per-sample records
        n = min(len(evals_a), len(evals_b))
        cfg_records = []
        for i in range(n):
            rec_a = evals_a[i]
            rec_b = evals_b[i]
            rec_combined = {
                "sample_id": rec_a["sample_id"],
                "subset": rec_a["subset"],
                "config": cfg,
                "question": rec_a["question"],
                "answer_user_visible": rec_a["answer_user_visible"],
                "reference_facts": rec_a["reference_facts"],
                "judge_a": rec_a,
                "judge_b": rec_b,
                "latency": rec_a["latency"],
                "tokens": rec_a["tokens"],
                "self_reflection": rec_a["self_reflection"]
            }
            cfg_records.append(rec_combined)
            all_eval_records.append(rec_combined)

        # Compute aggregate metrics for both judges
        metrics_a = aggregate_dataset_metrics([r["judge_a"]["metrics"] for r in cfg_records])
        metrics_b = aggregate_dataset_metrics([r["judge_b"]["metrics"] for r in cfg_records])
        summary_by_config[cfg] = {
            "judge_a_metrics": metrics_a,
            "judge_b_metrics": metrics_b,
            "sample_count": n
        }

    # Step 3: Compute Cross-Judge Consistency (Kappa) on Task R
    labels_a = []
    labels_b = []
    for r in all_eval_records:
        r_a = r.get("judge_a", {}).get("task_r", {}).get("evaluations", [])
        r_b = r.get("judge_b", {}).get("task_r", {}).get("evaluations", [])
        for ev_a, ev_b in zip(r_a, r_b):
            labels_a.append(ev_a.get("verdict"))
            labels_b.append(ev_b.get("verdict"))

    agree_rate, cross_kappa = compute_verdict_kappa(labels_a, labels_b)
    print(f"\n📊 Cross-Judge Agreement: {agree_rate*100:.1f}%, Cohen's Kappa = {cross_kappa:.4f}")

    # Export eval_records.jsonl
    eval_jsonl_path = os.path.join(RESULTS_DIR, "eval_records.jsonl")
    with open(eval_jsonl_path, "w", encoding="utf-8") as f:
        for r in all_eval_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Export eval_summary.json
    summary_out = {
        "summary_by_config": summary_by_config,
        "cross_judge_consistency": {"agreement": agree_rate, "kappa": cross_kappa},
        "validation_stats": {"judge_a": val_stats_a, "judge_b": val_stats_b}
    }
    summary_path = os.path.join(RESULTS_DIR, "eval_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(summary_out, ensure_ascii=False, indent=2))

    # Export human label sheet
    build_human_label_sheet(eval_jsonl_path, min_verdicts=120)

    print("\n✅ Evaluation Phase J completed successfully!")
    print(f" Saved records : {os.path.relpath(eval_jsonl_path, WORKSPACE_ROOT)}")
    print(f" Saved summary : {os.path.relpath(summary_path, WORKSPACE_ROOT)}")
    print(f" Saved card    : {os.path.relpath(judge_card_file, WORKSPACE_ROOT)}")
    return summary_out


def main():
    parser = argparse.ArgumentParser(description="Run Phase J Judge Evaluation")
    parser.add_argument("--dataset", default=os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4_reviewed.jsonl"))
    parser.add_argument("--configs", nargs="+", default=["raw_base", "dense_rag", "full_iuh", "oracle_context"])
    parser.add_argument("--with-pairwise", action="store_true", default=False)
    args = parser.parse_args()

    asyncio.run(execute_evaluation_phase_j(
        dataset_path=args.dataset,
        configs=args.configs,
        with_pairwise=args.with_pairwise
    ))


if __name__ == "__main__":
    main()
