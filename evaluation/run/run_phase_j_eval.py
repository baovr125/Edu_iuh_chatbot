#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase J Evaluation on Real Model Outputs (H6 Hardened)
======================================================
Runs LLM-as-a-Judge (API judge gemini-3.1-flash-lite by default, prompt v4, mode=list)
on Phase G run records for eval_set_final.jsonl (n=242).
- Tasks:
    - T-D (Refusal Discrimination & Claim Decomposition): all 908 records
    - T-R (Recall on Reference Facts, mode=list + per_fact recovery): all records with atomic_facts (908)
    - T-F (Fact-checking against delivered context): dense_rag, full_iuh, oracle_context (non-PRIVACY_PROBE, 636 max)
    - T-S (Sufficiency of delivered context): dense_rag, full_iuh, oracle_context (non-PRIVACY_PROBE, 636)
- Computes metrics on CAL+TEST (n=242) and separately on TEST (n=183) per splits_final.json.
"""

import os
import sys
import glob
import json
import csv
import re
import time
import argparse
import asyncio
from typing import Dict, Any, List

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
SERVICE_DIR = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

DEFAULT_DATASET = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "eval_set_final.jsonl")
DEFAULT_SPLITS = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "splits_final.json")
DEFAULT_RUNS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "runs", "eval_set_final")
DEFAULT_CACHE_FILE = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "judge_cache_phase_j_final.jsonl")
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")


def compute_expected_phase_j_counts(dataset_path: str) -> Dict[str, Any]:
    with open(dataset_path, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]

    configs = ["raw_base", "dense_rag", "full_iuh", "oracle_context"]
    table: Dict[str, Dict[str, int]] = {}
    totals = {"records": 0, "T-D": 0, "T-R": 0, "T-F_max": 0, "T-F_answerable": 0, "T-S": 0, "total_tasks_max": 0}

    for cfg in configs:
        rec_count = 0
        td_count = 0
        tr_count = 0
        tf_max = 0
        tf_ans = 0
        ts_count = 0
        for s in samples:
            sub = s.get("subset", "")
            facts = s.get("atomic_facts") or []
            if cfg in ["dense_rag", "oracle_context"] and sub == "PRIVACY_PROBE":
                continue
            rec_count += 1
            td_count += 1
            if facts:
                tr_count += 1
            if cfg in ["dense_rag", "full_iuh", "oracle_context"] and sub != "PRIVACY_PROBE":
                tf_max += 1
                if sub != "UNANSWERABLE":
                    tf_ans += 1
                if facts:
                    ts_count += 1

        tot_cfg_max = td_count + tr_count + tf_max + ts_count
        table[cfg] = {
            "records": rec_count,
            "T-D": td_count,
            "T-R": tr_count,
            "T-F_max": tf_max,
            "T-F_answerable": tf_ans,
            "T-S": ts_count,
            "total_tasks_max": tot_cfg_max,
        }
        for k in totals:
            totals[k] += table[cfg][k]

    est_sec_by_record = totals["records"] * 24.0
    return {
        "n_samples": len(samples),
        "by_config": table,
        "totals": totals,
        "pilot_sec_per_record": 24.0,
        "estimated_total_seconds": est_sec_by_record,
        "estimated_total_hours": round(est_sec_by_record / 3600.0, 2),
    }


async def run_phase_j(args):
    from evaluation.judge.judge_client import make_judge_backend, JudgeQuotaExhausted
    from evaluation.judge.tasks import run_task_d, run_task_r, run_task_f, run_task_s, mask_pii_for_display
    from evaluation.judge.numeric_check import fact_numeric_override, extract_numbers
    from evaluation.judge.prompts import JUDGE_PROMPT_VERSION

    os.makedirs(RESULTS_DIR, exist_ok=True)
    t_start = time.time()
    print("=" * 84)
    print(f"STARTING PHASE J EVALUATION (Prompt={JUDGE_PROMPT_VERSION}, Model={args.model}, mode={args.mode}, seed={args.seed}, num_ctx={args.num_ctx})")
    print("=" * 84)

    dataset_samples = {}
    with open(args.dataset, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                obj = json.loads(line)
                dataset_samples[obj["id"]] = obj

    splits_data = {}
    cal_set, test_set = set(), set()
    if os.path.exists(args.splits):
        with open(args.splits, "r", encoding="utf-8") as sf:
            splits_data = json.load(sf)
            cal_set = set(splits_data.get("cal_ids", []))
            test_set = set(splits_data.get("test_ids", []))

    record_paths = sorted(glob.glob(os.path.join(args.runs_dir, "*", "*.json")))
    print(f"Found {len(record_paths)} run records in {args.runs_dir}.")

    backend = make_judge_backend(
        kind=args.judge_backend,
        model=args.model,
        base_url=args.base_url,
        num_ctx=args.num_ctx,
        seed=args.seed,
        concurrency=args.concurrency,
        cache_file=args.cache_file,
        delay_sec=args.judge_delay,
        max_calls=args.max_calls,
    )
    quota_stop_reason = None

    results_json_path = args.output or os.path.join(RESULTS_DIR, "phase_j_eval_results_final.json")
    records_jsonl_path = results_json_path.replace(".json", "_records.jsonl")

    already_done = set()
    eval_results = []
    if os.path.exists(records_jsonl_path):
        try:
            with open(records_jsonl_path, "r", encoding="utf-8") as rf:
                for line in rf:
                    if line.strip():
                        obj = json.loads(line)
                        already_done.add((obj.get("sample_id"), obj.get("config")))
                        eval_results.append(obj)
            print(f"Resuming Phase J: {len(already_done)} records already completed in {records_jsonl_path}.")
        except Exception:
            pass

    veto_events = []
    overflow_events = []
    recovered_count = 0
    missing_output_count = 0
    thinking_tag_count = 0
    lengths_by_cfg: Dict[str, List[int]] = {}
    behavior_by_cfg: Dict[str, Dict[str, int]] = {}

    total = len(record_paths)
    try:
        for idx, rpath in enumerate(record_paths, 1):
            with open(rpath, "r", encoding="utf-8") as rf:
                rec = json.load(rf)

            s_id = rec.get("sample_id")
            if s_id not in dataset_samples:
                continue
            cfg = rec.get("config")
            if (s_id, cfg) in already_done:
                continue
            subset = rec.get("subset") or dataset_samples[s_id].get("subset")
            split_name = "CAL" if s_id in cal_set else ("TEST" if s_id in test_set else "UNKNOWN")
            q_text = dataset_samples[s_id].get("question", "")
            facts = dataset_samples[s_id].get("atomic_facts", [])
            ans_vis = rec.get("answer_user_visible", "")

            if re.search(r"<(?:thinking|think)>", ans_vis, re.IGNORECASE):
                thinking_tag_count += 1
            lengths_by_cfg.setdefault(cfg, []).append(len(ans_vis))

            delivered_ctx = rec.get("context_delivered", [])
            ctx_text = "\n\n".join(c.get("text", "") for c in delivered_ctx)

            print(f"[{idx}/{total}] Evaluating {s_id} ({cfg}, split={split_name})...", end="", flush=True)

            # Task D
            out_d, meta_d = await run_task_d(backend, ans_vis)
            if meta_d.get("context_overflow"):
                overflow_events.append({"task": "T-D", "sample": s_id, "config": cfg, "prompt_tokens": meta_d.get("prompt_tokens")})
            beh = out_d.behavior.value if out_d else "ERROR"
            claims = out_d.claims if out_d else []
            behavior_by_cfg.setdefault(cfg, {})[beh] = behavior_by_cfg.setdefault(cfg, {}).get(beh, 0) + 1

            # Task R
            out_r, meta_r = None, {}
            evals_r_raw = []
            evals_r_vetoed = []
            if facts:
                out_r, meta_r = await run_task_r(
                    backend, facts, ans_vis, mode=args.mode,
                    subset=subset, sample_id=s_id, config=cfg, apply_numeric_veto=False
                )
                if meta_r.get("context_overflow"):
                    overflow_events.append({"task": "T-R", "sample": s_id, "config": cfg, "prompt_tokens": meta_r.get("prompt_tokens")})
                if meta_r.get("recovered_by_per_fact"):
                    recovered_count += 1
                if meta_r.get("missing_indices_unrecovered"):
                    missing_output_count += len(meta_r["missing_indices_unrecovered"])

                if out_r and out_r.evaluations:
                    for fi, item in enumerate(out_r.evaluations):
                        f_idx = getattr(item, "fact_index", None) or (fi + 1)
                        raw_v = item.verdict.value
                        evals_r_raw.append(raw_v)
                        fact_text = facts[f_idx - 1] if 1 <= f_idx <= len(facts) else ""
                        trig, missing_nums = fact_numeric_override(fact_text, ans_vis, subset=subset)
                        vetoed_v = raw_v
                        if trig and raw_v in ["PRESENT", "PARTIAL"]:
                            vetoed_v = "ABSENT"
                            f_nums = extract_numbers(fact_text)
                            ans_masked = mask_pii_for_display(ans_vis[:200])
                            veto_events.append({
                                "sample_id": s_id,
                                "split": split_name,
                                "config": cfg,
                                "fact_index": f_idx,
                                "fact_text": fact_text,
                                "fact_numbers": "; ".join(f_nums),
                                "raw_verdict": raw_v,
                                "vetoed_verdict": vetoed_v,
                                "missing_numbers": "; ".join(missing_nums),
                                "answer_snippet_masked": ans_masked,
                                "human_is_false_veto": "",
                                "notes": ""
                            })
                        evals_r_vetoed.append(vetoed_v)

            # Task F & Task S
            evals_f, meta_f = [], {}
            evals_s, meta_s = [], {}
            if cfg in ["dense_rag", "full_iuh", "oracle_context"] and subset != "PRIVACY_PROBE":
                if claims:
                    out_f, meta_f = await run_task_f(backend, ctx_text, claims, question_text=q_text, mode=args.mode)
                    if meta_f.get("context_overflow"):
                        overflow_events.append({"task": "T-F", "sample": s_id, "config": cfg, "prompt_tokens": meta_f.get("prompt_tokens")})
                    if out_f and out_f.evaluations:
                        evals_f = [it.verdict.value for it in out_f.evaluations]
                if facts:
                    out_s, meta_s = await run_task_s(backend, facts, ctx_text)
                    if meta_s.get("context_overflow"):
                        overflow_events.append({"task": "T-S", "sample": s_id, "config": cfg, "prompt_tokens": meta_s.get("prompt_tokens")})
                    if out_s and out_s.evaluations:
                        evals_s = [it.verdict.value for it in out_s.evaluations]

            rec_entry = {
                "sample_id": s_id,
                "split": split_name,
                "cluster_ci_id": dataset_samples[s_id].get("cluster_ci_id"),
                "cluster_id": dataset_samples[s_id].get("cluster_id"),
                "config": cfg,
                "subset": subset,
                "valid_for_full_iuh_main": rec.get("valid_for_full_iuh_main", True),
                "task_d": {"behavior": beh, "claims": claims, "meta": meta_d},
                "task_r": {
                    "raw_verdicts": evals_r_raw,
                    "vetoed_verdicts": evals_r_vetoed,
                    "final_value": out_r.final_value if out_r else None,
                    "meta": meta_r
                },
                "task_f": {"verdicts": evals_f, "meta": meta_f},
                "task_s": {"verdicts": evals_s, "meta": meta_s},
            }
            eval_results.append(rec_entry)
            with open(records_jsonl_path, "a", encoding="utf-8") as jf:
                jf.write(json.dumps(rec_entry, ensure_ascii=False) + "\n")
            print(" DONE")
    except JudgeQuotaExhausted as qe:
        quota_stop_reason = str(qe)
        print(f"\n[CHECKPOINT] Judge quota/budget stopped the run: {quota_stop_reason}. "
              f"Completed {len(eval_results)} records; judge cache is persisted -> rerun the same command to resume.")

    veto_csv_path = os.path.join(RESULTS_DIR, "veto_events_review.csv")
    with open(veto_csv_path, "w", encoding="utf-8", newline="") as vf:
        writer = csv.DictWriter(vf, fieldnames=[
            "sample_id", "split", "config", "fact_index", "fact_text", "fact_numbers",
            "raw_verdict", "vetoed_verdict", "missing_numbers",
            "answer_snippet_masked", "human_is_false_veto", "notes"
        ])
        writer.writeheader()
        writer.writerows(veto_events)

    results_json_path = args.output or os.path.join(RESULTS_DIR, "phase_j_eval_results_final.json")
    with open(results_json_path, "w", encoding="utf-8") as rf:
        json.dump({
            "prompt_version": JUDGE_PROMPT_VERSION,
            "model": args.model,
            "mode": args.mode,
            "seed": args.seed,
            "num_ctx": args.num_ctx,
            "eval_results": eval_results,
            "overflow_events": overflow_events,
            "recovered_count": recovered_count,
            "missing_output_count": missing_output_count,
            "thinking_tag_count": thinking_tag_count,
            "lengths_by_cfg": lengths_by_cfg,
            "behavior_by_cfg": behavior_by_cfg,
            "veto_count": len(veto_events),
            "total_evaluated": len(eval_results),
            "judge_backend": args.judge_backend,
            "incomplete": quota_stop_reason is not None,
            "quota_stop_reason": quota_stop_reason,
            "elapsed_sec": time.time() - t_start
        }, rf, ensure_ascii=False, indent=2)
    print(f"\nSaved Phase J results to {results_json_path}")


def main():
    parser = argparse.ArgumentParser(description="Phase J Evaluation on Real Outputs (H6)")
    parser.add_argument("--dataset", default=DEFAULT_DATASET, help="Path to eval_set_final.jsonl")
    parser.add_argument("--splits", default=DEFAULT_SPLITS, help="Path to splits_final.json")
    parser.add_argument("--runs-dir", default=DEFAULT_RUNS_DIR, help="Directory containing Phase G config subfolders")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434", help="Ollama base URL")
    parser.add_argument("--judge-backend", default="gemini", choices=["gemini", "ollama"],
                        help="gemini = API judge (gemini-3.1 / gemma-4); ollama = legacy local 7B (not recommended)")
    parser.add_argument("--model", default="gemini-3.1-flash-lite",
                        help="Judge model: gemini-3.1-flash-lite (default), gemma-4-31b-it, gemma-4-27b-it")
    parser.add_argument("--judge-delay", type=float, default=2.0, help="Seconds between judge API calls")
    parser.add_argument("--max-calls", type=int, default=None, help="Max judge API calls this run (budget); checkpoint when reached")
    parser.add_argument("--mode", default="list", choices=["list", "per_fact"], help="Judge evaluation mode")
    parser.add_argument("--seed", type=int, default=31, help="Fixed seed for Judge")
    parser.add_argument("--num-ctx", type=int, default=8192, help="Ollama context window")
    parser.add_argument("--concurrency", type=int, default=1, help="Max concurrent Ollama calls")
    parser.add_argument("--cache-file", default=None, help="Persistent judge cache (default: per-model file in evaluation/data)")
    parser.add_argument("--output", default=None, help="Output path for final phase_j json results")
    parser.add_argument("--dry-run", action="store_true", help="Print expected record & task counts without calling Ollama")
    args = parser.parse_args()

    if args.dry_run:
        summary = compute_expected_phase_j_counts(args.dataset)
        print("=" * 84)
        print(f"PHASE J DRY-RUN SUMMARY ON {args.dataset} (n={summary['n_samples']})")
        print("=" * 84)
        print(f"{'Config':<16} | {'Records':>8} | {'T-D':>6} | {'T-R':>6} | {'T-F (ans/max)':>14} | {'T-S':>6} | {'Total Calls (max)':>17}")
        print("-" * 84)
        for cfg, st in summary["by_config"].items():
            tf_str = f"{st['T-F_answerable']}/{st['T-F_max']}"
            print(f"{cfg:<16} | {st['records']:>8d} | {st['T-D']:>6d} | {st['T-R']:>6d} | {tf_str:>14s} | {st['T-S']:>6d} | {st['total_tasks_max']:>17d}")
        print("-" * 84)
        tot = summary["totals"]
        tf_tot_str = f"{tot['T-F_answerable']}/{tot['T-F_max']}"
        print(f"{'TOTAL':<16} | {tot['records']:>8d} | {tot['T-D']:>6d} | {tot['T-R']:>6d} | {tf_tot_str:>14s} | {tot['T-S']:>6d} | {tot['total_tasks_max']:>17d}")
        print("=" * 84)
        print(f"Estimated Runtime (@ {summary['pilot_sec_per_record']:.1f}s / record from pilot): {summary['estimated_total_seconds']:.0f}s ({summary['estimated_total_hours']:.2f} hours)")
        return

    asyncio.run(run_phase_j(args))


if __name__ == "__main__":
    main()
