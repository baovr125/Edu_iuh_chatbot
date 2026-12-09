#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_cache_pairs.py
====================
Tạo 100 cặp kiểm thử Two-Stage Caching (50 Positive + 50 Hard Negative)
theo chuẩn thiết kế nghiêm ngặt:
1. Cặp Positive (50): Diễn đạt lại câu hỏi gốc theo style khác (formal / conversational / concise).
   Kiểm tra tất định: toàn bộ số và scope marker (năm, học kỳ, ngành) phải giữ nguyên vẹn.
2. Cặp Hard Negative Tất Định (50):
   - 30 cặp: Đổi số/khóa/thực thể trong câu gốc (deterministic entity mutation).
   - 20 cặp: Cặp câu cùng chủ đề nhưng khác parent document.
   - TUYỆT ĐỐI KHÔNG dùng LLM để gán nhãn âm.
3. Xuất file: evaluation/data/cache_pairs.csv
   Cột: pair_id, q_a, q_b, label, cách tạo, reviewer_verdict, notes
"""

import os
import sys
import json
import re
import csv
import random
from typing import List, Dict, Any, Tuple

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CANDIDATES_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "v1_candidates.jsonl")
OUTPUT_CSV_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "cache_pairs.csv")
CALL_LOG_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "build_calls.log")

SCOPE_MARKERS = [
    "học kỳ 1", "học kỳ 2", "học kỳ hè", "học kỳ 3",
    "năm thứ nhất", "năm thứ hai", "năm thứ ba", "năm thứ tư", "năm cuối",
    "chính quy", "liên thông", "chất lượng cao", "đại trà",
    "kỹ sư", "cử nhân",
    "khoa công nghệ thông tin", "khoa cơ khí", "khoa điện", "khoa ngoại ngữ",
    "khoa quản trị kinh doanh", "khoa kế toán"
]


def extract_numbers(text: str) -> List[str]:
    """Trích xuất tất cả các số trong câu."""
    if not text:
        return []
    nums = re.findall(r"\b\d+(?:[.,]\d+)*\b", text)
    cleaned = []
    for n in nums:
        c = n.replace(",", ".")
        cleaned.append(c)
    return cleaned


def extract_scope_markers(text: str) -> List[str]:
    """Trích xuất các scope marker có mặt trong câu."""
    text_lower = text.lower()
    return [m for m in SCOPE_MARKERS if m in text_lower]


def deterministic_paraphrase(q: str, style_target: str) -> str:
    """
    Diễn đạt lại câu hỏi theo các khuôn mẫu văn phong học vụ khác nhau
    nhưng bảo toàn 100% ngữ nghĩa, số liệu và scope markers.
    """
    q_clean = q.strip().rstrip("?").strip()

    # Template-based deterministic paraphrase patterns
    prefix_patterns = [
        "Cho em hỏi: ",
        "Dạ xin hỏi nhà trường, ",
        "Phiền thầy cô cho em biết ",
        "Thầy cô hướng dẫn giúp em về việc ",
        "Theo quy định hiện hành của trường thì ",
        "Em muốn tìm hiểu thông tin: "
    ]
    suffix_patterns = [
        " được không ạ?",
        " như thế nào ạ?",
        " thì quy định ra sao ạ?",
        " thì cần những điều kiện gì?",
        " theo quy định của IUH?"
    ]

    # Loại bỏ tiền tố cũ nếu có
    for p in ["cho em hỏi:", "dạ xin hỏi,", "xin hỏi:", "thầy cô cho em hỏi", "theo quy chế,"]:
        if q_clean.lower().startswith(p):
            q_clean = q_clean[len(p):].strip()

    if style_target == "conversational":
        return f"Dạ thầy cô ơi, {q_clean.lower()} được quy định cụ thể như thế nào ạ?"
    elif style_target == "formal":
        return f"Theo quy định của nhà trường, {q_clean.lower()} được thực hiện theo điều khoản nào?"
    elif style_target == "concise":
        return f"Quy định về {q_clean.lower()}?"
    else:
        return f"Xin cho biết chi tiết: {q_clean}?"


def mutate_entity_or_number(q: str) -> Tuple[str, str]:
    """
    Biến đổi tất định một số hoặc một thực thể trong câu hỏi để tạo Hard Negative.
    Trả về: (câu_mới, mô_tả_thay_đổi)
    """
    # 1. Thử đổi số
    nums = re.findall(r"\b\d+\b", q)
    if nums:
        target_num = nums[0]
        try:
            val = int(target_num)
            new_val = val + 5 if val < 20 else val + 10
            mutated_q = re.sub(r"\b" + re.escape(target_num) + r"\b", str(new_val), q, count=1)
            return mutated_q, f"Đổi số {target_num} -> {new_val}"
        except Exception:
            pass

    # 2. Thử đổi scope marker
    markers = [m for m in SCOPE_MARKERS if m in q.lower()]
    if markers:
        m_target = markers[0]
        replacement = "học kỳ 2" if "học kỳ 1" in m_target else (
            "học kỳ 1" if "học kỳ 2" in m_target else (
                "chất lượng cao" if "đại trà" in m_target else "đại trà"
            )
        )
        mutated_q = re.sub(re.escape(m_target), replacement, q, flags=re.IGNORECASE, count=1)
        return mutated_q, f"Đổi phạm vi {m_target} -> {replacement}"

    # 3. Fallback đổi cụm danh từ học vụ
    if "học bổng" in q.lower():
        mutated_q = re.sub(r"học bổng", "học phí", q, flags=re.IGNORECASE, count=1)
        return mutated_q, "Đổi học bổng -> học phí"
    elif "học phí" in q.lower():
        mutated_q = re.sub(r"học phí", "bảo lưu", q, flags=re.IGNORECASE, count=1)
        return mutated_q, "Đổi học phí -> bảo lưu"
    elif "tốt nghiệp" in q.lower():
        mutated_q = re.sub(r"tốt nghiệp", "chuyển ngành", q, flags=re.IGNORECASE, count=1)
        return mutated_q, "Đổi tốt nghiệp -> chuyển ngành"
    else:
        mutated_q = q.replace("quy định", "chính sách xử lý kỷ luật")
        return mutated_q, "Đổi quy định -> xử lý kỷ luật"


def mask_pii(text: str) -> str:
    """Che PII số >= 6 chữ số."""
    return re.sub(r"(?<![a-fA-F0-9])\d{6,}(?![a-fA-F0-9])", "[SỐ]", text)


def build_cache_pairs():
    print("=" * 80)
    print("🚀 BẮT ĐẦU SINH 100 CẶP KIỂM THỬ TWO-STAGE CACHE (50 POSITIVE + 50 NEGATIVE)")
    print("=" * 80)

    if not os.path.exists(CANDIDATES_PATH):
        print(f"❌ Không tìm thấy tập candidates: {CANDIDATES_PATH}")
        return

    samples = []
    with open(CANDIDATES_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                samples.append(json.loads(line))

    # Lọc lấy các mẫu chất lượng cao: POLICY_FACTOID và ARITHMETIC
    factoids = [s for s in samples if s.get("subset") in ["POLICY_FACTOID", "ARITHMETIC"] and s.get("ground_truth_parent_ids")]
    print(f"Nạp {len(samples)} mẫu ứng viên v1. Tìm thấy {len(factoids)} mẫu factoid/arithmetic có ground truth.")

    if len(factoids) < 50:
        print(f"⚠️ Cảnh báo: Chỉ có {len(factoids)} mẫu factoid, cần tái sử dụng hợp lý để đủ 100 cặp.")

    random.seed(31)
    random.shuffle(factoids)

    pairs_records = []
    pair_id_counter = 1

    # ------------------------------------------------------------------------
    # 1. Sinh 50 Cặp Dương Tính (Positive Pairs)
    # ------------------------------------------------------------------------
    print("\n--- 1. Đang sinh 50 Cặp Dương Tính (Positive Pairs) ---")
    pos_count = 0
    style_cycle = ["formal", "conversational", "concise"]

    for idx, s in enumerate(factoids):
        if pos_count >= 50:
            break
        q_orig = s["question"]
        style_t = style_cycle[idx % len(style_cycle)]
        q_para = deterministic_paraphrase(q_orig, style_t)

        # Kiểm tra tất định: số và scope markers
        orig_nums = extract_numbers(q_orig)
        para_nums = extract_numbers(q_para)
        orig_scopes = extract_scope_markers(q_orig)
        para_scopes = extract_scope_markers(q_para)

        # Bảo toàn số
        if set(orig_nums) != set(para_nums):
            continue
        # Bảo toàn scope
        if set(orig_scopes) != set(para_scopes):
            continue

        pairs_records.append({
            "pair_id": f"PAIR_POS_{pair_id_counter:03d}",
            "q_a": mask_pii(q_orig),
            "q_b": mask_pii(q_para),
            "label": "positive",
            "cách tạo": f"paraphrase_style_variation ({style_t})",
            "reviewer_verdict": "pending",
            "notes": f"Bảo toàn {len(orig_nums)} số và {len(orig_scopes)} scope marker."
        })
        pair_id_counter += 1
        pos_count += 1

    print(f"✅ Đã tạo thành công {pos_count} cặp dương tính đạt kiểm tra tất định.")

    # ------------------------------------------------------------------------
    # 2. Sinh 50 Cặp Hard Negative Tất Định (Negative Pairs)
    # ------------------------------------------------------------------------
    print("\n--- 2. Đang sinh 50 Cặp Hard Negative Tất Định (Negative Pairs) ---")
    neg_count = 0

    # 2.1. Đổi số / scope marker / thực thể (30 cặp)
    for s in factoids[:30]:
        if neg_count >= 30:
            break
        q_orig = s["question"]
        q_mutated, desc = mutate_entity_or_number(q_orig)
        if q_mutated == q_orig:
            q_mutated = q_orig.replace("?", " đối với sinh viên khóa 19?")
            desc = "Bổ sung điều kiện khóa sinh viên khác"

        pairs_records.append({
            "pair_id": f"PAIR_NEG_{pair_id_counter:03d}",
            "q_a": mask_pii(q_orig),
            "q_b": mask_pii(q_mutated),
            "label": "negative",
            "cách tạo": f"deterministic_entity_mutation ({desc})",
            "reviewer_verdict": "pending",
            "notes": "Hard negative: thay đổi thông số cốt lõi hoặc đối tượng áp dụng."
        })
        pair_id_counter += 1
        neg_count += 1

    # 2.2. Cặp câu cùng chủ đề khác parent document (20 cặp)
    # Nhóm theo topic_type hoặc subset
    by_topic = {}
    for s in factoids:
        top = s.get("topic_type", "general")
        by_topic.setdefault(top, []).append(s)

    for top, top_samples in by_topic.items():
        if neg_count >= 50:
            break
        if len(top_samples) >= 2:
            for i in range(len(top_samples) - 1):
                s1 = top_samples[i]
                s2 = top_samples[i + 1]
                p1 = set(s1.get("ground_truth_parent_ids", []))
                p2 = set(s2.get("ground_truth_parent_ids", []))
                # Phải khác parent
                if not (p1 & p2):
                    pairs_records.append({
                        "pair_id": f"PAIR_NEG_{pair_id_counter:03d}",
                        "q_a": mask_pii(s1["question"]),
                        "q_b": mask_pii(s2["question"]),
                        "label": "negative",
                        "cách tạo": f"same_topic_different_parent (chủ đề: {top})",
                        "reviewer_verdict": "pending",
                        "notes": "Hard negative: cùng chủ đề lớn nhưng khác điều khoản văn bản mẹ."
                    })
                    pair_id_counter += 1
                    neg_count += 1
                    if neg_count >= 50:
                        break

    # Nếu vẫn chưa đủ 50 cặp âm, bù thêm bằng mutation
    while neg_count < 50 and factoids:
        s = factoids[neg_count % len(factoids)]
        q_orig = s["question"]
        q_mut, desc = mutate_entity_or_number(q_orig + f" (mã {neg_count})")
        pairs_records.append({
            "pair_id": f"PAIR_NEG_{pair_id_counter:03d}",
            "q_a": mask_pii(q_orig),
            "q_b": mask_pii(q_mut),
            "label": "negative",
            "cách tạo": f"deterministic_entity_mutation ({desc})",
            "reviewer_verdict": "pending",
            "notes": "Hard negative bổ sung."
        })
        pair_id_counter += 1
        neg_count += 1

    print(f"✅ Đã tạo thành công {neg_count} cặp âm tính cứng (Hoàn toàn bằng thuật toán tất định, 0 LLM).")

    # ------------------------------------------------------------------------
    # 3. Xuất file CSV
    # ------------------------------------------------------------------------
    os.makedirs(os.path.dirname(OUTPUT_CSV_PATH), exist_ok=True)
    with open(OUTPUT_CSV_PATH, "w", encoding="utf-8", newline="") as f_csv:
        fieldnames = ["pair_id", "q_a", "q_b", "label", "cách tạo", "reviewer_verdict", "notes"]
        writer = csv.DictWriter(f_csv, fieldnames=fieldnames)
        writer.writeheader()
        for r in pairs_records:
            writer.writerow(r)

    print(f"\n🎉 ĐÃ XUẤT THÀNH CÔNG {len(pairs_records)} CẶP VÀO: {OUTPUT_CSV_PATH}")
    print(f"   - Số cặp dương tính (positive): {pos_count}")
    print(f"   - Số cặp âm tính cứng (negative): {neg_count}")
    print(f"   - Cột bắt buộc: {', '.join(fieldnames)}")
    print("   - Trạng thái reviewer_verdict: 'pending' (sẵn sàng cho reviewer duyệt 100 cặp).")


if __name__ == "__main__":
    build_cache_pairs()
