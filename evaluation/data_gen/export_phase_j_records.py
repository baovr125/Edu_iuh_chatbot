#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Export evaluation/results/phase_j_eval_results.json into evaluation/results/phase_j_pilot_records.jsonl
for compatibility with build_human_label_sheet_real.py.
"""

import os
import json

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")
DATA_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "data")

def main():
    results_path = os.path.join(RESULTS_DIR, "phase_j_eval_results.json")
    if not os.path.exists(results_path):
        print(f"Error: {results_path} does not exist yet.")
        return

    with open(results_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    eval_results = data.get("eval_results", [])
    
    # Load dataset samples for atomic_facts
    dataset_samples = {}
    pilot_file = os.path.join(DATA_DIR, "pilot_v4.jsonl")
    with open(pilot_file, "r", encoding="utf-8") as pf:
        for line in pf:
            if line.strip():
                obj = json.loads(line)
                dataset_samples[obj["id"]] = obj

    output_jsonl = os.path.join(RESULTS_DIR, "phase_j_pilot_records.jsonl")
    with open(output_jsonl, "w", encoding="utf-8") as out_f:
        for rec in eval_results:
            s_id = rec.get("sample_id")
            facts = dataset_samples.get(s_id, {}).get("atomic_facts", [])
            claims = rec.get("task_d", {}).get("claims", [])
            r_vetoed = rec.get("task_r", {}).get("vetoed_verdicts", [])
            f_verdicts = rec.get("task_f", {}).get("verdicts", [])
            
            task_r_evals = [
                {"fact_index": i + 1, "verdict": v}
                for i, v in enumerate(r_vetoed)
            ]
            
            task_f_evals = [
                {"claim": c, "verdict": v}
                for c, v in zip(claims, f_verdicts)
            ]

            ctx_delivered = [{"text": t} for t in rec.get("context_short", [])]

            transformed = {
                "sample_id": s_id,
                "config": rec.get("config"),
                "question": rec.get("question"),
                "answer_user_visible": rec.get("answer_user_visible"),
                "context_delivered": ctx_delivered,
                "atomic_facts": facts,
                "task_r": {"evaluations": task_r_evals},
                "task_f": {"evaluations": task_f_evals}
            }
            out_f.write(json.dumps(transformed, ensure_ascii=False) + "\n")

    print(f"✅ Successfully exported {len(eval_results)} records to {output_jsonl}")

if __name__ == "__main__":
    main()
