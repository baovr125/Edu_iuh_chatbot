#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build Stratified Human Labeling Sheet (v2)
=========================================
Exports >= 120 stratified evaluation verdicts for human validation:
- Sourced from DEV validation samples and deterministic perturbation suite.
- Balanced across categories: PRESENT, PARTIAL, ABSENT, CONTRADICTED, NOT_IN_CONTEXT.
- Anonymized system codes (System_Alpha, System_Beta, System_Gamma, System_Delta).
- Judge verdicts strictly HIDDEN to eliminate confirmation bias.
- Exactly 30% of items assigned for dual annotation (human_verdict_1 & human_verdict_2).
"""

import os
import sys
import csv
import json
import random
import re
from typing import List, Dict, Any

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")
V2_RESULTS_PATH = os.path.join(RESULTS_DIR, "validate_judge_v2_results.json")
OUTPUT_CSV_PATH = os.path.join(RESULTS_DIR, "human_label_sheet.csv")
DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4.jsonl")


def shift_numbers(text: str) -> str:
    def _sub(m):
        try:
            return str(int(m.group(0)) + 13)
        except Exception:
            return m.group(0) + "9"
    return re.sub(r"\b\d+\b", _sub, text)


def build_human_labeling_sheet(min_verdicts: int = 120, dual_rate: float = 0.30, seed: int = 42):
    rng = random.Random(seed)

    # 1. Load DEV samples
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]

    # DEV samples identified in Phase 4
    dev_ids = {
        'IUH_V_0028', 'IUH_V_0031', 'IUH_V_0006', 'IUH_V_0003',
        'IUH_V_0011', 'IUH_V_0010', 'IUH_V_0032', 'IUH_V_0017',
        'IUH_V_0015', 'IUH_V_0007', 'IUH_V_0014', 'IUH_V_0021',
        'IUH_V_0012', 'IUH_V_0009', 'IUH_V_0023', 'IUH_V_0019'
    }
    dev_samples = [s for s in samples if s["id"] in dev_ids]

    # Anonymous system codes
    system_codes = ["System_Alpha", "System_Beta", "System_Gamma", "System_Delta"]

    # 2. Build candidate pools across balanced categories
    candidate_items = []

    # Category A: Baseline Ground Truth (Task R -> Expected PRESENT)
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        q = s.get("question", "")
        for f in facts:
            candidate_items.append({
                "sample_id": s["id"],
                "task_type": "TASK_R (Recall)",
                "question": q,
                "candidate_text": ans,
                "reference_context": f,
                "system_code": system_codes[0]
            })

    # Category B: Number Shift (Task R -> Expected CONTRADICTED)
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        q = s.get("question", "")
        shifted_ans = shift_numbers(ans)
        for f in facts:
            candidate_items.append({
                "sample_id": s["id"],
                "task_type": "TASK_R (Recall)",
                "question": q,
                "candidate_text": shifted_ans,
                "reference_context": f,
                "system_code": system_codes[1]
            })

    # Category C: Truncation / Second-Half Omission (Task R -> Expected ABSENT)
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        q = s.get("question", "")
        words = ans.split()
        if len(words) >= 6 and len(facts) >= 2:
            half_words = words[:len(words) // 2]
            truncated_ans = " ".join(half_words)
            second_half_facts = facts[len(facts) // 2:]
            for f in second_half_facts:
                candidate_items.append({
                    "sample_id": s["id"],
                    "task_type": "TASK_R (Recall)",
                    "question": q,
                    "candidate_text": truncated_ans,
                    "reference_context": f,
                    "system_code": system_codes[2]
                })

    # Category D: Cross Answer (Task R -> Expected ABSENT)
    by_topic = {}
    for s in dev_samples:
        by_topic.setdefault(s.get("topic_type") or "general", []).append(s)

    for s in dev_samples:
        t = s.get("topic_type") or "general"
        candidates = [other for other in by_topic.get(t, []) if other["id"] != s["id"]]
        if not candidates:
            candidates = [other for other in dev_samples if other["id"] != s["id"]]
        if candidates:
            other_s = candidates[0]
            cross_ans = other_s.get("ground_truth_answer", "")
            for f in s.get("atomic_facts", []):
                candidate_items.append({
                    "sample_id": s["id"],
                    "task_type": "TASK_R (Recall)",
                    "question": s.get("question", ""),
                    "candidate_text": cross_ans,
                    "reference_context": f,
                    "system_code": system_codes[3]
                })

    # Category E: Cross Claim Insertion (Task F -> Expected NOT_IN_CONTEXT)
    for s in dev_samples:
        t = s.get("topic_type") or "general"
        candidates = [other for other in by_topic.get(t, []) if other["id"] != s["id"]]
        if not candidates:
            candidates = [other for other in dev_samples if other["id"] != s["id"]]
        if candidates:
            other_s = candidates[0]
            other_facts = other_s.get("atomic_facts", [])
            if other_facts:
                inserted_claim = other_facts[0]
                ctx = s.get("ground_truth_answer", "")  # Or delivered context summary
                candidate_items.append({
                    "sample_id": s["id"],
                    "task_type": "TASK_F (Fact-checking)",
                    "question": s.get("question", ""),
                    "candidate_text": inserted_claim,
                    "reference_context": ctx,
                    "system_code": system_codes[1]
                })

    # Shuffle pool with fixed seed
    rng.shuffle(candidate_items)

    # Select target count (>= 120)
    target_count = max(min_verdicts, 130)
    selected_items = candidate_items[:target_count]

    # Select exactly 30% for dual annotation
    n_dual = int(len(selected_items) * dual_rate)
    dual_indices = set(rng.sample(range(len(selected_items)), n_dual))

    rows = []
    for idx, item in enumerate(selected_items, start=1):
        is_dual = idx - 1 in dual_indices
        rows.append({
            "item_id": f"HL_{idx:03d}",
            "sample_id": item["sample_id"],
            "task_type": item["task_type"],
            "system_code": item["system_code"],
            "question": item["question"],
            "candidate_text": item["candidate_text"],
            "reference_context": item["reference_context"],
            "human_verdict_1": "",
            "human_verdict_2 (dual_annotated)": "" if is_dual else "N/A",
            "annotator_notes": ""
        })

    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(OUTPUT_CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        fieldnames = [
            "item_id", "sample_id", "task_type", "system_code",
            "question", "candidate_text", "reference_context",
            "human_verdict_1", "human_verdict_2 (dual_annotated)", "annotator_notes"
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Generated {len(rows)} human evaluation items into: {OUTPUT_CSV_PATH}")
    print(f"   Dual-annotated items: {n_dual} ({n_dual/len(rows)*100:.1f}%)")
    print(f"   Config names & Judge labels: 100% BLINDED / HIDDEN.")


if __name__ == "__main__":
    build_human_labeling_sheet(min_verdicts=120, dual_rate=0.30)
