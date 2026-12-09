#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Import Review Verdicts from Human Review CSV
============================================
Reads reviewer verdicts (OK/FIX/DROP) from a CSV review file,
updates review_status, and exports a new `<dataset>_reviewed.jsonl` file.
Does NOT overwrite existing dataset.
"""

import os
import sys
import csv
import json
import argparse
from typing import Dict, Any

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "data")


def import_review_verdicts(csv_path: str, dataset_path: str, out_path: str = None) -> Dict[str, Any]:
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Review CSV not found: {csv_path}")
    if not os.path.exists(dataset_path):
        raise FileNotFoundError(f"Dataset JSONL not found: {dataset_path}")

    if not out_path:
        base, ext = os.path.splitext(dataset_path)
        out_path = f"{base}_reviewed{ext}"

    # 1. Read verdicts from CSV
    verdicts = {}
    notes_map = {}
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sample_id = row.get("id", "").strip()
            if not sample_id:
                continue
            raw_v = row.get("reviewer_verdict (OK/FIX/DROP)", "").strip().upper()
            notes = row.get("notes", "").strip()
            if raw_v == "OK":
                verdicts[sample_id] = "approved"
            elif raw_v == "FIX":
                verdicts[sample_id] = "needs_fix"
            elif raw_v == "DROP":
                verdicts[sample_id] = "dropped"
            else:
                verdicts[sample_id] = "pending"
            notes_map[sample_id] = notes

    # 2. Update and export JSONL
    stats = {"approved": 0, "needs_fix": 0, "dropped": 0, "pending": 0, "total": 0}
    updated_rows = []

    with open(dataset_path, "r", encoding="utf-8") as f_in:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            sample_id = item.get("id")
            status = verdicts.get(sample_id, "pending")
            item["review_status"] = status
            if sample_id in notes_map and notes_map[sample_id]:
                item["reviewer_notes"] = notes_map[sample_id]
            stats[status] = stats.get(status, 0) + 1
            stats["total"] += 1
            updated_rows.append(item)

    with open(out_path, "w", encoding="utf-8") as f_out:
        for row in updated_rows:
            f_out.write(json.dumps(row, ensure_ascii=False) + "\n")

    print("================================================================================")
    print("📊 IMPORT REVIEW VERDICTS SUMMARY")
    print("================================================================================")
    print(f" Source CSV     : {os.path.relpath(csv_path, WORKSPACE_ROOT)}")
    print(f" Source Dataset : {os.path.relpath(dataset_path, WORKSPACE_ROOT)}")
    print(f" Output Dataset : {os.path.relpath(out_path, WORKSPACE_ROOT)}")
    print(f" Total Samples  : {stats['total']}")
    print(f"   - Approved   : {stats['approved']}")
    print(f"   - Needs Fix  : {stats['needs_fix']}")
    print(f"   - Dropped    : {stats['dropped']}")
    print(f"   - Pending    : {stats['pending']}")
    print("================================================================================")
    return stats


def main():
    parser = argparse.ArgumentParser(description="Import reviewer verdicts into dataset JSONL")
    parser.add_argument("--csv", default=os.path.join(DATA_DIR, "pilot_v4_review.csv"))
    parser.add_argument("--dataset", default=os.path.join(DATA_DIR, "pilot_v4.jsonl"))
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    import_review_verdicts(args.csv, args.dataset, args.out)


if __name__ == "__main__":
    main()
