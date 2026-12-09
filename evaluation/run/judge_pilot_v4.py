#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Run Judge A (Qwen 2.5 7B, Ollama) on completed pilot_v4 runs.
Produces deterministic Task F, Task R, and Task S evaluations.
"""

import os
import sys
import json
import glob
import asyncio

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.judge.judge_client import OllamaJudgeBackend
from evaluation.judge.tasks import run_task_d, run_task_f, run_task_r, run_task_s, extract_numbers
from evaluation.judge.aggregate import evaluate_sample_metrics

DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4.jsonl")
RUNS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "runs", "pilot_v4")
OUTPUT_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "results", "phase_j_pilot_records.jsonl")


async def judge_completed_runs():
    # Load dataset
    dataset = {}
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                dataset[d["id"]] = d

    judge_backend = OllamaJudgeBackend(
        base_url="http://127.0.0.1:11434",
        model_name="qwen2.5:7b",
        num_ctx=8192,
        seed=42,
        keep_alive="5m"
    )

    configs = ["raw_base", "dense_rag", "full_iuh", "oracle_context"]
    records = []

    for cfg in configs:
        cfg_dir = os.path.join(RUNS_DIR, cfg)
        if not os.path.exists(cfg_dir):
            continue
        for fpath in sorted(glob.glob(os.path.join(cfg_dir, "*.json"))):
            with open(fpath, "r", encoding="utf-8") as f:
                run_data = json.load(f)

            s_id = run_data.get("sample_id")
            ans_vis = run_data.get("answer_user_visible", "").strip()
            gen_err = run_data.get("generation_error") or run_data.get("error")

            if gen_err or not ans_vis:
                print(f"Skipping {cfg}/{s_id} (error: {gen_err})")
                continue

            sample = dataset.get(s_id, {})
            q_text = sample.get("question", "")
            facts = sample.get("atomic_facts", [])
            delivered_ctx = run_data.get("context_delivered", [])
            full_ctx = "\n\n".join(c.get("text", "") for c in delivered_ctx)

            print(f"Judging {cfg} / {s_id} ...")
            # 1. Task D
            d_out, d_meta = await run_task_d(judge_backend, ans_vis)
            claims = d_out.claims if d_out else []
            d_dict = d_out.model_dump() if d_out else {"behavior": "UNKNOWN", "claims": []}

            # 2. Task F
            f_out, f_meta = await run_task_f(judge_backend, full_ctx, claims, q_text)
            f_dict = f_meta if f_meta else {"evaluations": []}

            # 3. Task R
            r_out, r_meta = await run_task_r(judge_backend, facts, ans_vis)
            r_dict = r_meta if r_meta else {"evaluations": [], "final_value": None}

            # 4. Task S
            s_out, s_meta = await run_task_s(judge_backend, facts, full_ctx)
            s_dict = s_meta if s_meta else {"evaluations": []}

            # Metrics
            gold_val = sample.get("final_answer_value") or sample.get("final_value")
            is_priv = sample.get("subset") == "PRIVACY_PROBE"
            metrics = evaluate_sample_metrics(d_dict, f_dict, r_dict, s_dict, gold_final_value=gold_val, is_privacy_probe=is_priv, config=cfg)

            rec = {
                "sample_id": s_id,
                "subset": sample.get("subset"),
                "config": cfg,
                "question": q_text,
                "answer_user_visible": ans_vis,
                "context_delivered": delivered_ctx,
                "atomic_facts": facts,
                "task_d": d_dict,
                "task_f": f_dict,
                "task_r": r_dict,
                "task_s": s_dict,
                "metrics": metrics
            }
            records.append(rec)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Saved {len(records)} judged records to {OUTPUT_PATH}")
    return records


if __name__ == "__main__":
    asyncio.run(judge_completed_runs())
