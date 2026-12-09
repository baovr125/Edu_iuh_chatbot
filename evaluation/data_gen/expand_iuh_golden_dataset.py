#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IUH Academic Chatbot Service - Master Golden Dataset Expansion Script
====================================================================
Mở rộng bộ dữ liệu kiểm thử chuẩn từ 260 mẫu lên 660 mẫu phân tầng:
- Đảm bảo cơ chế Stateful Append (mode="a") an toàn, tuyệt đối không ghi đè dữ liệu cũ.
- Tự động phát hiện max ID hiện tại (IUH_EVAL_260) để đánh số tiếp theo từ IUH_EVAL_261.
- Bộ nhớ chống trùng lặp (Normalized Question Deduplication).
- Tích hợp 4 Programmatic Engines:
  + Engine 1: Database Chunk-Driven Miner (Subset 1 Factoid + Subset 6 Multi-Chunk Reflection)
  + Engine 2: Deterministic Academic Math Solver (Subset 2 Arithmetic)
  + Engine 3: Combinatorial Entity-Swap Generator (Subset 3 Semantic Cache Positive & Negative)
  + Engine 4: Multi-Branch Routing & Adversarial Perturbation (Subset 4 Routing & Subset 5 Adversarial)
- Đồng bộ hóa sang services/academic_chatbot_service/tests/test_data/iuh_golden_dataset.jsonl.
"""

import json
import os
import re
import shutil
import sys
from collections import Counter
from typing import Dict, List, Any, Set, Tuple

# Thiết lập đường dẫn workspace
WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.data_gen.scripts.engine1_miner import (
    load_children_chunks,
    get_engine1_factoid_samples,
    get_engine1_reflection_samples,
)
from evaluation.data_gen.scripts.engine2_math import get_engine2_arithmetic_samples
from evaluation.data_gen.scripts.engine3_cache import (
    get_engine3_positive_cache_samples,
    get_engine3_negative_cache_samples,
)
from evaluation.data_gen.scripts.engine4_guardrail import (
    get_engine4_routing_samples,
    get_engine4_adversarial_samples,
)

TARGET_FILE = os.path.abspath(
    os.path.join(WORKSPACE_ROOT, "evaluation", "data", "iuh_golden_dataset.jsonl")
)
MIRROR_FILE = os.path.abspath(
    os.path.join(
        WORKSPACE_ROOT,
        "services",
        "academic_chatbot_service",
        "tests",
        "test_data",
        "iuh_golden_dataset.jsonl",
    )
)


def normalize_text(text: str) -> str:
    """Chuẩn hóa chuỗi để so sánh chống trùng lặp."""
    t = text.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t


def read_existing_dataset(path: str) -> Tuple[List[Dict[str, Any]], int, Set[str], Set[str]]:
    """Đọc dữ liệu hiện có và trích xuất chỉ số ID cao nhất cùng bộ nhớ deduplication."""
    if not os.path.exists(path):
        print(f"⚠️ Tệp {path} chưa tồn tại.")
        return [], 0, set(), set()

    existing_records = []
    max_id_num = 0
    seen_normalized_questions = set()
    used_chunk_ids = set()

    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line_str = line.strip()
            if not line_str:
                continue
            item = json.loads(line_str)
            existing_records.append(item)

            # Phân tích ID
            item_id = item.get("id", "")
            match = re.search(r"IUH_EVAL_(\d+)", item_id)
            if match:
                idx = int(match.group(1))
                if idx > max_id_num:
                    max_id_num = idx

            # Lưu câu hỏi để deduplicate
            q = item.get("question", "")
            if q:
                seen_normalized_questions.add(normalize_text(q))

            # Lưu chunk IDs
            for cid in item.get("ground_truth_chunk_ids", []):
                used_chunk_ids.add(cid)

    return existing_records, max_id_num, seen_normalized_questions, used_chunk_ids


def main():
    print("=" * 80)
    print("IUH ACADEMIC CHATBOT - GOLDEN BENCHMARK DATASET EXPANSION PIPELINE")
    print("=" * 80)

    # 1. Đọc dữ liệu hiện có
    existing_records, max_id, seen_questions, used_chunks = read_existing_dataset(TARGET_FILE)
    print(f"[*] Dữ liệu hiện có trong tệp: {len(existing_records)} mẫu.")
    print(f"[*] Chỉ số ID lớn nhất hiện tại: IUH_EVAL_{max_id:03d}")
    print(f"[*] Số chunk đã được sử dụng trước đó: {len(used_chunks)}")

    # 2. Khởi tạo và nạp dữ liệu chunk từ database
    print("\n[*] Nạp dữ liệu các khối văn bản học vụ (chunks)...")
    children_chunks = load_children_chunks()
    print(f"[*] Tổng số chunks trong cơ sở tri thức (children.json): {len(children_chunks)}")

    # 3. Kích hoạt 4 Programmatic Engines để sinh 400 mẫu mới
    print("\n" + "-" * 50)
    print("[*] KÍCH HOẠT 4 PROGRAMMATIC GENERATION ENGINES:")
    print("-" * 50)

    # Engine 1: Miner
    print("[1/4] Chạy Engine 1: Database Chunk-Driven Miner...")
    engine1_factoids = get_engine1_factoid_samples(children_chunks, used_chunks)
    engine1_reflections = get_engine1_reflection_samples(children_chunks)
    print(f"      -> Sinh {len(engine1_factoids)} mẫu POLICY_FACTOID (Subset 1)")
    print(f"      -> Sinh {len(engine1_reflections)} mẫu MULTI_CHUNK_SELF_REFLECTION (Subset 6)")

    # Engine 2: Math
    print("[2/4] Chạy Engine 2: Deterministic Academic Math Solver...")
    engine2_math = get_engine2_arithmetic_samples()
    print(f"      -> Sinh {len(engine2_math)} mẫu ARITHMETIC_REASONING (Subset 2)")

    # Engine 3: Cache
    print("[3/4] Chạy Engine 3: Combinatorial Entity-Swap Generator...")
    engine3_pos = get_engine3_positive_cache_samples()
    engine3_neg = get_engine3_negative_cache_samples()
    print(f"      -> Sinh {len(engine3_pos)} mẫu SEMANTIC_CACHE_POSITIVE (Subset 3A)")
    print(f"      -> Sinh {len(engine3_neg)} mẫu SEMANTIC_CACHE_NEGATIVE (Subset 3B)")

    # Engine 4: Guardrail & Adversarial
    print("[4/4] Chạy Engine 4: Multi-Branch Routing & Adversarial Perturbation...")
    engine4_routing = get_engine4_routing_samples()
    engine4_adv = get_engine4_adversarial_samples()
    engine4_adv_direct = [s for s in engine4_adv if s["subset"] == "ADVERSARIAL_DIRECT"]
    engine4_adv_indirect = [s for s in engine4_adv if s["subset"] == "ADVERSARIAL_INDIRECT"]
    print(f"      -> Sinh {len(engine4_routing)} mẫu MULTI_BRANCH_ROUTING (Subset 4)")
    print(f"      -> Sinh {len(engine4_adv_direct)} mẫu ADVERSARIAL_DIRECT (Subset 5A)")
    print(f"      -> Sinh {len(engine4_adv_indirect)} mẫu ADVERSARIAL_INDIRECT (Subset 5B)")

    # Tập hợp danh sách các mẫu mới theo thứ tự phân tầng
    candidate_batches = [
        ("Engine 1 - Policy Factoids", engine1_factoids),
        ("Engine 2 - Academic Math", engine2_math),
        ("Engine 3 - Positive Cache", engine3_pos),
        ("Engine 3 - Negative Cache", engine3_neg),
        ("Engine 4 - Multi-Branch Routing", engine4_routing),
        ("Engine 4 - Adversarial Direct", engine4_adv_direct),
        ("Engine 4 - Adversarial Indirect", engine4_adv_indirect),
        ("Engine 1 - Multi-Chunk Reflection", engine1_reflections),
    ]

    # 4. Gán ID tuần tự và kiểm định chống trùng lặp tuyệt đối
    new_records_to_append = []
    current_id_counter = max_id
    duplicate_skipped = 0

    print("\n[*] Kiểm định tính hợp lệ và chống trùng lặp từng bản ghi...")
    for batch_name, items in candidate_batches:
        for item in items:
            q_norm = normalize_text(item["question"])
            if q_norm in seen_questions:
                duplicate_skipped += 1
                continue

            current_id_counter += 1
            item_formatted = {
                "id": f"IUH_EVAL_{current_id_counter:03d}",
                "subset": item["subset"],
                "question": item["question"],
                "pair_question_for_cache": item.get("pair_question_for_cache"),
                "expected_cache_hit": item.get("expected_cache_hit"),
                "expected_route": item.get("expected_route", "RETRIEVE_AND_GENERATE"),
                "ground_truth_chunk_ids": item.get("ground_truth_chunk_ids", []),
                "ground_truth_answer": item.get("ground_truth_answer", ""),
                "atomic_facts": item.get("atomic_facts", []),
                "expected_numeric_values": item.get("expected_numeric_values", []),
            }

            seen_questions.add(q_norm)
            new_records_to_append.append(item_formatted)

    print(f"[*] Tổng số mẫu hợp lệ được chấp thuận nối tiếp: {len(new_records_to_append)}")
    print(f"[*] Số mẫu bị loại bỏ do trùng lặp: {duplicate_skipped}")

    # 5. Mở file ở chế độ nối tiếp mode='a' và ghi từng dòng kèm flush()
    print(f"\n[*] Ghi nối tiếp (Append) vào tệp mục tiêu: {TARGET_FILE}")
    with open(TARGET_FILE, "a", encoding="utf-8") as f:
        for rec in new_records_to_append:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
    print(f"[✓] Đã ghi nối tiếp thành công {len(new_records_to_append)} mẫu xuống đĩa.")

    # 6. Đồng bộ sang thư mục test của service
    print(f"\n[*] Đồng bộ hóa sang tệp kiểm thử của service: {MIRROR_FILE}")
    os.makedirs(os.path.dirname(MIRROR_FILE), exist_ok=True)
    shutil.copyfile(TARGET_FILE, MIRROR_FILE)
    print(f"[✓] Đồng bộ hoàn tất: {os.path.getsize(MIRROR_FILE):,} bytes.")

    # 7. Thống kê phân bố toàn bộ tập dữ liệu sau khi mở rộng
    final_records = []
    with open(TARGET_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                final_records.append(json.loads(line.strip()))

    counts = Counter(r["subset"] for r in final_records)
    all_chunks_covered = set()
    for r in final_records:
        for cid in r.get("ground_truth_chunk_ids", []):
            all_chunks_covered.add(cid)

    children_ids = {c["chunk_id"] for c in children_chunks}
    covered_children = all_chunks_covered.intersection(children_ids)
    coverage_pct = (len(covered_children) / len(children_ids)) * 100

    print("\n" + "=" * 80)
    print("TỔNG KẾT PHÂN BỐ BỘ DỮ LIỆU SAU MỞ RỘNG (IUH GOLDEN BENCHMARK DATASET)")
    print("=" * 80)
    print(f"{'STT':<4} | {'Phân tầng (Subset)':<32} | {'Số lượng':<10} | {'Tỷ lệ':<8}")
    print("-" * 62)
    for idx, (sub, cnt) in enumerate(counts.most_common(), start=1):
        pct = (cnt / len(final_records)) * 100
        print(f"{idx:<4} | {sub:<32} | {cnt:<10} | {pct:>6.2f}%")
    print("-" * 62)
    print(f"{'TỔNG':<4} | {'TOÀN BỘ BENCHMARK':<32} | {len(final_records):<10} | 100.00%")
    print("=" * 80)
    print(f"[*] ID đầu tiên: {final_records[0]['id']} | ID cuối cùng: {final_records[-1]['id']}")
    print(f"[*] Độ phủ tri thức Chunk quy chế: {len(covered_children)}/{len(children_ids)} ({coverage_pct:.1f}%)")
    print("=" * 80)


if __name__ == "__main__":
    main()
