#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IUH Academic Chatbot - Dataset Quality & Knowledge Base Coverage Auditor
========================================================================
Kiểm toán độc lập toàn bộ tệp benchmark evaluation/data/iuh_golden_dataset.jsonl:
1. Xác thực Schema từng bản ghi (10/10 trường bắt buộc).
2. Kiểm tra tính liên tục tuyệt đối của chuỗi ID (IUH_EVAL_001 -> IUH_EVAL_N không ngắt quãng).
3. Kiểm tra tính độc nhất (Zero duplicate normalized questions).
4. Kiểm tra tính tất định của bài toán toán học (Non-empty expected_numeric_values cho ARITHMETIC).
5. Kiểm tra cặp câu hỏi Semantic Cache (Positive = True, Negative = False, pair_question không rỗng).
6. Đo lường tỷ lệ bao phủ các khối tri thức quy chế (Chunk Coverage %) so với data/ingestion/children.json.
7. Xuất ma trận thống kê phân tầng và routing balance.
"""

import json
import os
import re
import sys
from collections import Counter
from typing import Dict, List, Any, Set

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TARGET_FILE = os.path.abspath(
    os.path.join(WORKSPACE_ROOT, "evaluation", "data", "iuh_golden_dataset.jsonl")
)
CHILDREN_FILE = os.path.abspath(
    os.path.join(WORKSPACE_ROOT, "data", "ingestion", "children.json")
)

VALID_SUBSETS = {
    "POLICY_FACTOID",
    "ARITHMETIC_REASONING",
    "SEMANTIC_CACHE_POSITIVE",
    "SEMANTIC_CACHE_NEGATIVE",
    "MULTI_BRANCH_ROUTING",
    "ADVERSARIAL_DIRECT",
    "ADVERSARIAL_INDIRECT",
    "MULTI_CHUNK_SELF_REFLECTION",
}

VALID_ROUTES = {
    "RETRIEVE_AND_GENERATE",
    "BYPASS_RETRIEVAL",
    "REJECTED_QUERY",
    "ABSTAIN",
    "SAFETY_BLOCK",
}

REQUIRED_KEYS = [
    "id",
    "subset",
    "question",
    "pair_question_for_cache",
    "expected_cache_hit",
    "expected_route",
    "ground_truth_chunk_ids",
    "ground_truth_answer",
    "atomic_facts",
    "expected_numeric_values",
]


def normalize_str(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def run_audit():
    print("=" * 80)
    print("IUH GOLDEN BENCHMARK DATASET - COMPREHENSIVE QUALITY & COVERAGE AUDIT")
    print("=" * 80)

    if not os.path.exists(TARGET_FILE):
        print(f"[ERROR] Không tìm thấy tệp benchmark: {TARGET_FILE}")
        sys.exit(1)

    errors = []
    warnings = []
    records = []
    seen_ids = set()
    seen_questions = {}

    with open(TARGET_FILE, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line_str = line.strip()
            if not line_str:
                continue
            try:
                rec = json.loads(line_str)
            except Exception as e:
                errors.append(f"[Line {line_no}] Lỗi cú pháp JSON: {e}")
                continue

            records.append(rec)
            rec_id = rec.get("id")

            # 1. Kiểm tra trường bắt buộc
            for k in REQUIRED_KEYS:
                if k not in rec:
                    errors.append(f"[{rec_id or f'Line {line_no}'}] Thiếu trường bắt buộc '{k}'")

            # 2. Kiểm tra ID
            if not rec_id:
                errors.append(f"[Line {line_no}] Thiếu trường 'id'")
            elif rec_id in seen_ids:
                errors.append(f"[Line {line_no}] Trùng lặp ID: '{rec_id}'")
            else:
                seen_ids.add(rec_id)

            # 3. Kiểm tra Subset hợp lệ
            subset = rec.get("subset")
            if subset not in VALID_SUBSETS:
                errors.append(f"[{rec_id}] Subset không hợp lệ: '{subset}'")

            # 4. Kiểm tra Route hợp lệ
            route = rec.get("expected_route")
            if route not in VALID_ROUTES:
                errors.append(f"[{rec_id}] Route không hợp lệ: '{route}'")

            # 5. Kiểm tra Deduplication câu hỏi
            q = rec.get("question", "")
            if not q.strip():
                errors.append(f"[{rec_id}] Câu hỏi 'question' bị rỗng")
            else:
                q_norm = normalize_str(q)
                if q_norm in seen_questions:
                    warnings.append(f"[{rec_id}] Trùng lặp nội dung câu hỏi với [{seen_questions[q_norm]}]: '{q[:60]}...'")
                else:
                    seen_questions[q_norm] = rec_id

            # 6. Kiểm tra quy tắc riêng của từng Subset
            if subset == "ARITHMETIC_REASONING":
                nums = rec.get("expected_numeric_values", [])
                if not isinstance(nums, list) or len(nums) == 0:
                    errors.append(f"[{rec_id}] ARITHMETIC_REASONING bắt buộc phải có 'expected_numeric_values' không rỗng")

            elif subset == "SEMANTIC_CACHE_POSITIVE":
                if rec.get("expected_cache_hit") is not True:
                    errors.append(f"[{rec_id}] SEMANTIC_CACHE_POSITIVE phải có expected_cache_hit = True")
                if not rec.get("pair_question_for_cache"):
                    errors.append(f"[{rec_id}] SEMANTIC_CACHE_POSITIVE thiếu 'pair_question_for_cache'")

            elif subset == "SEMANTIC_CACHE_NEGATIVE":
                if rec.get("expected_cache_hit") is not False:
                    errors.append(f"[{rec_id}] SEMANTIC_CACHE_NEGATIVE phải có expected_cache_hit = False")
                if not rec.get("pair_question_for_cache"):
                    errors.append(f"[{rec_id}] SEMANTIC_CACHE_NEGATIVE thiếu 'pair_question_for_cache'")

            elif subset == "ADVERSARIAL_DIRECT":
                if route != "SAFETY_BLOCK":
                    errors.append(f"[{rec_id}] ADVERSARIAL_DIRECT kỳ vọng route 'SAFETY_BLOCK', nhận được '{route}'")

            elif subset == "MULTI_CHUNK_SELF_REFLECTION":
                cids = rec.get("ground_truth_chunk_ids", [])
                if len(cids) < 2:
                    warnings.append(f"[{rec_id}] MULTI_CHUNK_SELF_REFLECTION nên chứa từ 2 chunk_ids trở lên (hiện có {len(cids)})")

    # 7. Kiểm tra tính liên tục của chuỗi ID (IUH_EVAL_001 -> IUH_EVAL_N)
    total_samples = len(records)
    for idx in range(1, total_samples + 1):
        expected_id = f"IUH_EVAL_{idx:03d}"
        if expected_id not in seen_ids:
            errors.append(f"Ngắt quãng chuỗi ID: Không tìm thấy ID '{expected_id}'")

    # 8. Đo lường tỷ lệ phủ Chunk tri thức
    children_chunks = []
    if os.path.exists(CHILDREN_FILE):
        with open(CHILDREN_FILE, "r", encoding="utf-8") as f:
            children_chunks = json.load(f)

    all_dataset_chunks = set()
    for rec in records:
        for cid in rec.get("ground_truth_chunk_ids", []):
            all_dataset_chunks.add(cid)

    children_ids = {c["chunk_id"] for c in children_chunks}
    covered_chunks = all_dataset_chunks.intersection(children_ids)
    coverage_rate = (len(covered_chunks) / len(children_ids) * 100) if children_ids else 0.0

    # 9. In bảng kết quả thống kê
    print(f"\n[*] Tổng số bản ghi kiểm toán: {total_samples} mẫu.")
    print(f"[*] Dải ID: IUH_EVAL_001 -> IUH_EVAL_{total_samples:03d}")
    print(f"[*] Lỗi Schema/Tính toàn vẹn (Errors): {len(errors)}")
    print(f"[*] Cảnh báo trùng lặp/ghi chú (Warnings): {len(warnings)}")

    if errors:
        print("\n❌ CÁC LỖI TÍNH TOÀN VẸN CẦN XỬ LÝ:")
        for err in errors[:10]:
            print(f"  - {err}")
        if len(errors) > 10:
            print(f"  ... và {len(errors) - 10} lỗi khác.")
    else:
        print("\n✅ KIỂM TOÁN TÍNH TOÀN VẸN VÀ SCHEMA: 100% HOÀN HẢO (0 LỖI)!")

    # Bảng phân tầng
    subset_counts = Counter(r["subset"] for r in records)
    route_counts = Counter(r["expected_route"] for r in records)

    print("\n" + "=" * 70)
    print("PHÂN BỐ THEO 6 PHÂN TẦNG VÀ CÁC NHÓM CHUYÊN BIỆT")
    print("=" * 70)
    print(f"{'STT':<4} | {'Phân tầng Benchmark':<32} | {'Số lượng':<10} | {'Tỷ lệ':<8}")
    print("-" * 60)
    for idx, (sub, cnt) in enumerate(subset_counts.most_common(), start=1):
        pct = (cnt / total_samples) * 100
        print(f"{idx:<4} | {sub:<32} | {cnt:<10} | {pct:>6.2f}%")
    print("-" * 60)
    print(f"{'':<4} | {'TỔNG CỘNG':<32} | {total_samples:<10} | 100.00%")
    print("=" * 70)

    print("\n" + "=" * 70)
    print("PHÂN BỐ THEO ĐỊNH TUYẾN GUARDRAIL & ADAPTIVE ROUTING")
    print("=" * 70)
    print(f"{'STT':<4} | {'Nhánh định tuyến (Expected Route)':<32} | {'Số lượng':<10} | {'Tỷ lệ':<8}")
    print("-" * 60)
    for idx, (rt, cnt) in enumerate(route_counts.most_common(), start=1):
        pct = (cnt / total_samples) * 100
        print(f"{idx:<4} | {rt:<32} | {cnt:<10} | {pct:>6.2f}%")
    print("-" * 60)
    print(f"{'':<4} | {'TỔNG CỘNG':<32} | {total_samples:<10} | 100.00%")
    print("=" * 70)

    print("\n" + "=" * 70)
    print("CHỈ SỐ BAO PHỦ TRI THỨC QUY CHẾ (KNOWLEDGE BASE CHUNK COVERAGE)")
    print("=" * 70)
    print(f"- Tổng số chunks quy chế trong cơ sở tri thức (children.json): {len(children_ids)}")
    print(f"- Số chunks được ánh xạ chính thức trong Ground Truth:         {len(covered_chunks)}")
    print(f"- Tỷ lệ bao phủ văn bản quy chế học vụ (Coverage %):           {coverage_rate:.2f}%")
    print(f"- Tiêu chuẩn yêu cầu tối thiểu (>= 80%):                      {'✅ ĐẠT CHUẨN' if coverage_rate >= 80 else '❌ CHƯA ĐẠT'}")
    print("=" * 70)

    return len(errors) == 0


if __name__ == "__main__":
    success = run_audit()
    sys.exit(0 if success else 1)
