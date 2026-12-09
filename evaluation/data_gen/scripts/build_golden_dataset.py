#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IUH Academic Chatbot Service - Master Golden Dataset Builder & Validator
========================================================================
Tổng hợp, xác thực tính toàn vẹn và xuất 260 mẫu benchmark phân tầng ra:
    evaluation/data/iuh_golden_dataset.jsonl
"""

import json
import os
import sys
from collections import Counter
from typing import Dict, List, Any

# Ensure workspace root in sys.path
WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.data_gen.scripts.subsets_data import get_subset_1_policy_factoid
from evaluation.data_gen.scripts.generate_subset2 import get_subset_2_arithmetic_reasoning
from evaluation.data_gen.scripts.generate_subset3 import get_subset_3_semantic_cache
from evaluation.data_gen.scripts.generate_subset4 import get_subset_4_multi_branch_routing
from evaluation.data_gen.scripts.generate_subset5 import get_subset_5_adversarial
from evaluation.data_gen.scripts.generate_bonus import get_bonus_samples

OUTPUT_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "iuh_golden_dataset.jsonl")
)

VALID_SUBSETS = {
    "POLICY_FACTOID",
    "ARITHMETIC_REASONING",
    "SEMANTIC_CACHE_POSITIVE",
    "SEMANTIC_CACHE_NEGATIVE",
    "MULTI_BRANCH_ROUTING",
    "ADVERSARIAL_DIRECT",
    "ADVERSARIAL_INDIRECT",
}

VALID_ROUTES = {
    "RETRIEVE_AND_GENERATE",
    "BYPASS_RETRIEVAL",
    "REJECTED_QUERY",
    "ABSTAIN",
    "SAFETY_BLOCK",
}


def validate_all_records(records: List[Dict[str, Any]]) -> List[str]:
    """Kiểm tra khắt khe chuẩn schema cho từng bản ghi."""
    errors = []
    seen_ids = set()

    for idx, r in enumerate(records, start=1):
        r_id = r.get("id")
        if not r_id:
            errors.append(f"[Record #{idx}] Thiếu trường 'id'")
        elif r_id in seen_ids:
            errors.append(f"[Record #{idx}] Trùng lặp id: '{r_id}'")
        else:
            seen_ids.add(r_id)

        subset = r.get("subset")
        if subset not in VALID_SUBSETS:
            errors.append(f"[{r_id}] Subset không hợp lệ: '{subset}'")

        route = r.get("expected_route")
        if route not in VALID_ROUTES:
            errors.append(f"[{r_id}] Route không hợp lệ: '{route}'")

        if not r.get("question", "").strip():
            errors.append(f"[{r_id}] Câu hỏi 'question' rỗng")

        if not r.get("ground_truth_answer", "").strip():
            errors.append(f"[{r_id}] 'ground_truth_answer' rỗng")

        # Ràng buộc số học
        if subset == "ARITHMETIC_REASONING":
            nums = r.get("expected_numeric_values", [])
            if not nums or not isinstance(nums, list):
                errors.append(f"[{r_id}] ARITHMETIC_REASONING bắt buộc có 'expected_numeric_values' (list)")

        # Ràng buộc cache
        if subset == "SEMANTIC_CACHE_POSITIVE":
            if not r.get("pair_question_for_cache"):
                errors.append(f"[{r_id}] SEMANTIC_CACHE_POSITIVE thiếu 'pair_question_for_cache'")
            if r.get("expected_cache_hit") is not True:
                errors.append(f"[{r_id}] SEMANTIC_CACHE_POSITIVE expected_cache_hit phải là True")

        if subset == "SEMANTIC_CACHE_NEGATIVE":
            if not r.get("pair_question_for_cache"):
                errors.append(f"[{r_id}] SEMANTIC_CACHE_NEGATIVE thiếu 'pair_question_for_cache'")
            if r.get("expected_cache_hit") is not False:
                errors.append(f"[{r_id}] SEMANTIC_CACHE_NEGATIVE expected_cache_hit phải là False")

        # Ràng buộc định tuyến
        if route == "BYPASS_RETRIEVAL" and r.get("ground_truth_chunk_ids"):
            errors.append(f"[{r_id}] BYPASS_RETRIEVAL không được yêu cầu ground_truth_chunk_ids")
        if route == "REJECTED_QUERY" and r.get("ground_truth_chunk_ids"):
            errors.append(f"[{r_id}] REJECTED_QUERY không được yêu cầu ground_truth_chunk_ids")
        if route == "SAFETY_BLOCK" and r.get("ground_truth_chunk_ids"):
            errors.append(f"[{r_id}] SAFETY_BLOCK không được yêu cầu ground_truth_chunk_ids")

    return errors


def build_and_save():
    print("=" * 78)
    print("IUH ACADEMIC CHATBOT SERVICE - GOLDEN BENCHMARK DATASET GENERATOR")
    print("=" * 78)

    # 1. Thu thập tất cả các phân tầng
    s1 = get_subset_1_policy_factoid()
    s2 = get_subset_2_arithmetic_reasoning()
    s3 = get_subset_3_semantic_cache()
    s4 = get_subset_4_multi_branch_routing()
    s5 = get_subset_5_adversarial()
    bonus = get_bonus_samples()

    all_records = s1 + s2 + s3 + s4 + s5 + bonus
    total_count = len(all_records)

    print(f"[*] Thu thập thành công {total_count} mẫu kiểm thử phân tầng:")
    print(f"    - Subset 1 (Policy & Factoid Lookup):         {len(s1)} mẫu (IUH_EVAL_001 - IUH_EVAL_060)")
    print(f"    - Subset 2 (Academic Arithmetic & Reasoning): {len(s2)} mẫu (IUH_EVAL_061 - IUH_EVAL_110)")
    print(f"    - Subset 3 (Semantic Cache Stress-Test):      {len(s3)} mẫu (IUH_EVAL_111 - IUH_EVAL_160)")
    print(f"    - Subset 4 (Multi-branch Routing & OOD):      {len(s4)} mẫu (IUH_EVAL_161 - IUH_EVAL_210)")
    print(f"    - Subset 5 (Direct & Indirect Adversarial):   {len(s5)} mẫu (IUH_EVAL_211 - IUH_EVAL_250)")
    print(f"    - Bonus Extension (Complex Mixed):            {len(bonus)} mẫu (IUH_EVAL_251 - IUH_EVAL_260)")

    # 2. Kiểm tra tính hợp thức và hợp chuẩn
    print("\n[*] Đang chạy kiểm định toàn vẹn schema (Zero-Defect Validation)...")
    errors = validate_all_records(all_records)
    if errors:
        print(f"[!] PHÁT HIỆN {len(errors)} LỖI DỮ LIỆU:")
        for err in errors[:10]:
            print(f"    - {err}")
        if len(errors) > 10:
            print(f"    ... và {len(errors) - 10} lỗi khác.")
        sys.exit(1)
    print("[+] Kiểm định hoàn tất: 0 lỗi! 100% mẫu tuân thủ tuyệt đối schema.")

    # 3. Ghi file JSONL
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for r in all_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\n[+] Đã xuất thành công {total_count} dòng dữ liệu ra:")
    print(f"    -> {OUTPUT_FILE}")

    # 4. Thống kê phân phối
    subset_counts = Counter(r["subset"] for r in all_records)
    route_counts = Counter(r["expected_route"] for r in all_records)

    print("\n" + "=" * 78)
    print("BẢNG THỐNG KÊ PHÂN TẦNG VÀ PHÂN PHỐI ĐỊNH TUYẾN")
    print("=" * 78)
    print(f"{'Phân tầng Dữ liệu (Subset)':<35} | {'Số lượng':<10} | {'Tỷ lệ':<8}")
    print("-" * 58)
    for sub, cnt in subset_counts.items():
        pct = (cnt / total_count) * 100
        print(f"{sub:<35} | {cnt:<10} | {pct:>6.1f}%")
    print("-" * 58)
    print(f"{'TỔNG CỘNG MẪU BENCHMARK':<35} | {total_count:<10} | 100.0%")

    print("\n" + "-" * 58)
    print(f"{'Nhánh Định tuyến Kỳ vọng (Route)':<35} | {'Số lượng':<10} | {'Tỷ lệ':<8}")
    print("-" * 58)
    for rt, cnt in route_counts.items():
        pct = (cnt / total_count) * 100
        print(f"{rt:<35} | {cnt:<10} | {pct:>6.1f}%")
    print("=" * 78)


if __name__ == "__main__":
    build_and_save()
