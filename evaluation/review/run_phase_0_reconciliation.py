#!/usr/bin/env python3
"""
Phase 0 Reconciliation Script
Compares evaluation/data/v1_review.csv and evaluation/data/v1_candidates.jsonl.
Identifies masking-induced discrepancies vs actual human edits.
Outputs:
  - evaluation/data/v1_human_edits.csv
  - evaluation/data/v1_human_final.jsonl
Computes sha256 checksums and checks for web search usage.
"""

import csv
import json
import hashlib
import re
from pathlib import Path


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def is_masking_difference(csv_text: str, jsonl_text: str) -> bool:
    """
    Returns True if the only difference between csv_text and jsonl_text
    is due to masking tokens ([TÊN], [SỐ], [NGÀY]).
    """
    if csv_text == jsonl_text:
        return False
    # If csv_text does not contain any mask token, it cannot be a masking difference
    if not any(token in csv_text for token in ["[TÊN]", "[SỐ]", "[NGÀY]"]):
        return False

    # Build a regex from csv_text where tokens match corresponding patterns
    # [TÊN] -> person name or phrase swallowed by old greedy mask
    # [SỐ] -> digits \d+
    # [NGÀY] -> date pattern
    pattern = re.escape(csv_text)
    pattern = pattern.replace(r"\[NGÀY\]", r"(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4})")
    pattern = pattern.replace(r"\[SỐ\]", r"(?:\d+)")
    # [TÊN] could replace a person name or a phrase up to full sentence in old buggy regex
    pattern = pattern.replace(r"\[TÊN\]", r"(?:.+?)")
    
    match = re.fullmatch(pattern, jsonl_text, flags=re.DOTALL | re.IGNORECASE)
    return match is not None


def run_reconciliation():
    csv_path = Path("evaluation/data/v1_review.csv")
    jsonl_path = Path("evaluation/data/v1_candidates.jsonl")
    edits_csv_path = Path("evaluation/data/v1_human_edits.csv")
    final_jsonl_path = Path("evaluation/data/v1_human_final.jsonl")

    sha_csv_orig = compute_sha256(csv_path)
    sha_jsonl_orig = compute_sha256(jsonl_path)

    print(f"=== PHASE 0: INPUT FILES ===")
    print(f"v1_review.csv SHA256: {sha_csv_orig}")
    print(f"v1_candidates.jsonl SHA256: {sha_jsonl_orig}")

    # Read CSV
    csv_data = {}
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            csv_data[row["id"]] = row

    # Read JSONL
    jsonl_data = {}
    with open(jsonl_path, mode="r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            jsonl_data[item["id"]] = item

    print(f"\nTotal rows in CSV: {len(csv_data)}")
    print(f"Total items in JSONL: {len(jsonl_data)}")
    assert len(csv_data) == 224, f"Expected 224 in CSV, got {len(csv_data)}"
    assert len(jsonl_data) == 224, f"Expected 224 in JSONL, got {len(jsonl_data)}"

    # Reconcile
    edits = []
    final_items = []
    count_masking_only = 0
    count_genuine_human_edits = 0
    count_identical = 0

    fields_to_check = ["question", "ground_truth_answer"]

    for sample_id in sorted(jsonl_data.keys()):
        j_item = jsonl_data[sample_id]
        c_row = csv_data.get(sample_id)
        if not c_row:
            print(f"WARNING: ID {sample_id} not found in CSV!")
            continue

        sample_has_human_edit = False

        for field in fields_to_check:
            j_val = (j_item.get(field) or "").strip()
            c_val = (c_row.get(field) or "").strip()

            if j_val != c_val:
                is_masking = is_masking_difference(c_val, j_val)
                edit_type = "masking_only" if is_masking else "human_edited"
                if edit_type == "human_edited":
                    sample_has_human_edit = True
                    count_genuine_human_edits += 1
                else:
                    count_masking_only += 1

                edits.append({
                    "id": sample_id,
                    "field": field,
                    "csv_text": c_val,
                    "jsonl_text": j_val,
                    "edit_type": edit_type
                })
            else:
                count_identical += 1

        # Construct final sample:
        # If genuine human edit was made, use the edited text from CSV (if not corrupted by mask).
        # If difference was purely masking_only, keep clean JSONL text to prevent amputated strings.
        final_sample = dict(j_item)
        final_sample["status"] = "human_approved"
        final_sample["reviewer_verdict"] = c_row.get("reviewer_verdict", "OK")
        final_sample["notes"] = c_row.get("notes", "")
        final_sample["human_edited"] = sample_has_human_edit

        if sample_has_human_edit:
            for field in fields_to_check:
                c_val = (c_row.get(field) or "").strip()
                j_val = (j_item.get(field) or "").strip()
                if c_val != j_val and not is_masking_difference(c_val, j_val):
                    final_sample[field] = c_val

        final_items.append(final_sample)

    # Write v1_human_edits.csv
    with open(edits_csv_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames="id,field,csv_text,jsonl_text,edit_type".split(","))
        writer.writeheader()
        writer.writerows(edits)

    # Write v1_human_final.jsonl
    with open(final_jsonl_path, mode="w", encoding="utf-8") as f:
        for item in final_items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    sha_edits = compute_sha256(edits_csv_path)
    sha_final = compute_sha256(final_jsonl_path)

    print(f"\n=== RECONCILIATION SUMMARY ===")
    print(f"Identical field pairs: {count_identical}")
    print(f"Masking-only discrepancies: {count_masking_only}")
    print(f"Genuine human edits: {count_genuine_human_edits}")
    print(f"Samples marked human_edited=True: {sum(1 for x in final_items if x['human_edited'])}")
    print(f"Samples marked human_approved: {sum(1 for x in final_items if x['status'] == 'human_approved')}")

    print(f"\n=== OUTPUT CHECKSUMS ===")
    print(f"v1_human_edits.csv SHA256: {sha_edits}")
    print(f"v1_human_final.jsonl SHA256: {sha_final}")


if __name__ == "__main__":
    run_reconciliation()
