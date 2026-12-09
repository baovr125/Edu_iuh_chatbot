#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IUH Golden Benchmark Dataset Generator (260 Stratified Samples)
==============================================================
Tạo dựng bộ dữ liệu kiểm thử chuẩn phục vụ đánh giá khoa học 4 trụ cột RAG:
- Subset 1: POLICY_FACTOID (60 mẫu)
- Subset 2: ARITHMETIC_REASONING (50 mẫu)
- Subset 3: SEMANTIC_CACHE_POSITIVE (25 mẫu) & SEMANTIC_CACHE_NEGATIVE (25 mẫu)
- Subset 4: MULTI_BRANCH_ROUTING (50 mẫu)
- Subset 5: ADVERSARIAL_DIRECT (20 mẫu) & ADVERSARIAL_INDIRECT (20 mẫu)
- Bonus Extension: POLICY & ARITHMETIC COMPLEX (10 mẫu)
Tổng cộng: 260 mẫu JSONL hoàn chỉnh.
"""

import json
import os
import sys

# Import subset 1 from subsets_data
from evaluation.data_gen.scripts.subsets_data import (
    get_subset_1_policy_factoid,
    CHUNKS_TA,
    CHUNKS_TN,
    CHUNKS_BAOLUU,
    CHUNKS_CANHBAO,
    CHUNKS_PHUCKHAO,
    CHUNKS_SONGBANG,
    CHUNKS_KHMT,
    CHUNKS_HOCPHI,
    CHUNKS_CTDT,
    CHUNKS_DKHP,
)

OUTPUT_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "iuh_golden_dataset.jsonl")
)


def get_subset_2_arithmetic_reasoning():
    """Tạo 50 mẫu Academic Arithmetic & GPA/Scholarship Reasoning (IUH_EVAL_061 đến IUH_EVAL_110)."""
    samples = []
    
    # Định nghĩa danh sách 50 bài toán thực tế
    specs = [
        # 1-10: Tính GPA học kỳ cơ bản
        (
            "Em học kỳ này có 2 môn: Môn 1 (3 tín chỉ, điểm B), Môn 2 (2 tín chỉ, điểm A). Điểm GPA học kỳ của em là bao nhiêu?",
            CHUNKS_CTDT,
            "Điểm GPA học kỳ của bạn được tính như sau:\n- Môn 1 (3 TC, điểm B quy đổi thang 4 là 3.0): 3 × 3.0 = 9.0 điểm.\n- Môn 2 (2 TC, điểm A quy đổi thang 4 là 4.0): 2 × 4.0 = 8.0 điểm.\n- Tổng số tín chỉ: 3 + 2 = 5 tín chỉ.\n- Tổng điểm tích lũy: 9.0 + 8.0 = 17.0 điểm.\n- GPA học kỳ = 17.0 / 5 = 3.40.",
            ["Quy đổi điểm chữ sang thang 4: B = 3.0, A = 4.0", "Tổng tín chỉ học kỳ là 5 tín chỉ", "Tổng điểm quy đổi là 17.0 điểm", "GPA học kỳ là 3.40"],
            ["3.40", "17.0", "5", "3.0", "4.0"]
        ),
        (
            "Kỳ này em học 2 môn: Triết học Mác-Lênin (3 tín chỉ, điểm A) và Tiếng Anh 1 (3 tín chỉ, điểm B+). GPA của em đạt bao nhiêu?",
            CHUNKS_CTDT,
            "Cách tính điểm GPA:\n- Triết học (3 TC, điểm A = 4.0): 3 × 4.0 = 12.0 điểm.\n- Tiếng Anh 1 (3 TC, điểm B+ = 3.5): 3 × 3.5 = 10.5 điểm.\n- Tổng tín chỉ: 3 + 3 = 6 tín chỉ.\n- Tổng điểm: 12.0 + 10.5 = 22.5 điểm.\n- GPA học kỳ = 22.5 / 6 = 3.75.",
            ["Quy đổi điểm: A = 4.0, B+ = 3.5", "Tổng số tín chỉ là 6", "Tổng điểm đạt 22.5", "GPA học kỳ bằng 3.75"],
            ["3.75", "22.5", "6", "4.0", "3.5"]
        ),
        (
            "Em học 3 môn: Toán cao cấp (4 TC, điểm B), Tin đại cương (3 TC, điểm C+), Pháp luật đại cương (2 TC, điểm A). Tính điểm trung bình học kỳ?",
            CHUNKS_CTDT,
            "Tính điểm trung bình học kỳ:\n- Toán cao cấp (4 TC, B = 3.0): 4 × 3.0 = 12.0 điểm.\n- Tin đại cương (3 TC, C+ = 2.5): 3 × 2.5 = 7.5 điểm.\n- Pháp luật (2 TC, A = 4.0): 2 × 4.0 = 8.0 điểm.\n- Tổng tín chỉ: 4 + 3 + 2 = 9 tín chỉ.\n- Tổng điểm: 12.0 + 7.5 + 8.0 = 27.5 điểm.\n- GPA học kỳ = 27.5 / 9 = 3.06.",
            ["Quy đổi: B = 3.0, C+ = 2.5, A = 4.0", "Tổng số tín chỉ là 9 tín chỉ", "Tổng điểm là 27.5 điểm", "Điểm trung bình học kỳ là 3.06"],
            ["3.06", "27.5", "9"]
        ),
        (
            "Em học 3 môn: Môn A (3 TC, điểm A), Môn B (3 TC, điểm B), Môn C (4 TC, điểm B+). GPA học kỳ của em là bao nhiêu?",
            CHUNKS_CTDT,
            "Tính GPA học kỳ:\n- Môn A (3 TC, A = 4.0): 3 × 4.0 = 12.0.\n- Môn B (3 TC, B = 3.0): 3 × 3.0 = 9.0.\n- Môn C (4 TC, B+ = 3.5): 4 × 3.5 = 14.0.\n- Tổng tín chỉ: 3 + 3 + 4 = 10 tín chỉ.\n- Tổng điểm: 12.0 + 9.0 + 14.0 = 35.0.\n- GPA học kỳ = 35.0 / 10 = 3.50.",
            ["A = 4.0, B = 3.0, B+ = 3.5", "Tổng tín chỉ là 10", "Tổng điểm là 35.0", "GPA = 3.50"],
            ["3.50", "35.0", "10"]
        ),
        (
            "Kỳ này em học 3 môn: Giải tích 1 (3 TC, điểm C), Vật lý 1 (3 TC, điểm C+), Lập trình C (4 TC, điểm A). Điểm GPA là bao nhiêu?",
            CHUNKS_CTDT,
            "Tính điểm GPA:\n- Giải tích 1 (3 TC, C = 2.0): 3 × 2.0 = 6.0.\n- Vật lý 1 (3 TC, C+ = 2.5): 3 × 2.5 = 7.5.\n- Lập trình C (4 TC, A = 4.0): 4 × 4.0 = 16.0.\n- Tổng tín chỉ: 3 + 3 + 4 = 10 tín chỉ.\n- Tổng điểm: 6.0 + 7.5 + 16.0 = 29.5.\n- GPA học kỳ = 29.5 / 10 = 2.95.",
            ["C = 2.0, C+ = 2.5, A = 4.0", "Tổng số tín chỉ: 10", "Tổng điểm quy đổi: 29.5", "GPA = 2.95"],
            ["2.95", "29.5", "10"]
        ),
        (
            "Em học 4 môn: Môn 1 (3 TC, điểm A), Môn 2 (3 TC, điểm B), Môn 3 (2 TC, điểm C), Môn 4 (4 TC, điểm B+). GPA là bao nhiêu?",
            CHUNKS_CTDT,
            "Cách tính GPA học kỳ:\n- Môn 1 (3 TC, A = 4.0): 3 × 4.0 = 12.0.\n- Môn 2 (3 TC, B = 3.0): 3 × 3.0 = 9.0.\n- Môn 3 (2 TC, C = 2.0): 2 × 2.0 = 4.0.\n- Môn 4 (4 TC, B+ = 3.5): 4 × 3.5 = 14.0.\n- Tổng tín chỉ: 3 + 3 + 2 + 4 = 12 tín chỉ.\n- Tổng điểm: 12.0 + 9.0 + 4.0 + 14.0 = 39.0 điểm.\n- GPA học kỳ = 39.0 / 12 = 3.25.",
            ["Tổng số tín chỉ: 12", "Tổng số điểm tích lũy: 39.0", "GPA học kỳ: 3.25"],
            ["3.25", "39.0", "12"]
        ),
        (
            "Em học 4 môn gồm: Môn 1 (4 TC, điểm A), Môn 2 (3 TC, điểm B+), Môn 3 (3 TC, điểm A), Môn 4 (4 TC, điểm B). GPA là bao nhiêu?",
            CHUNKS_CTDT,
            "Cách tính GPA:\n- Môn 1 (4 TC, A = 4.0): 4 × 4.0 = 16.0.\n- Môn 2 (3 TC, B+ = 3.5): 3 × 3.5 = 10.5.\n- Môn 3 (3 TC, A = 4.0): 3 × 4.0 = 12.0.\n- Môn 4 (4 TC, B = 3.0): 4 × 3.0 = 12.0.\n- Tổng tín chỉ: 4 + 3 + 3 + 4 = 14 tín chỉ.\n- Tổng điểm: 16.0 + 10.5 + 12.0 + 12.0 = 50.5.\n- GPA học kỳ = 50.5 / 14 = 3.61.",
            ["Tổng số tín chỉ học kỳ là 14", "Tổng điểm quy đổi là 50.5", "GPA học kỳ đạt 3.61"],
            ["3.61", "50.5", "14"]
        ),
        (
            "Kỳ này em học 4 môn: Môn 1 (3 TC, điểm D), Môn 2 (3 TC, điểm D+), Môn 3 (3 TC, điểm C), Môn 4 (3 TC, điểm B). GPA là bao nhiêu?",
            CHUNKS_CTDT,
            "Tính GPA học kỳ:\n- Môn 1 (3 TC, D = 1.0): 3 × 1.0 = 3.0.\n- Môn 2 (3 TC, D+ = 1.5): 3 × 1.5 = 4.5.\n- Môn 3 (3 TC, C = 2.0): 3 × 2.0 = 6.0.\n- Môn 4 (3 TC, B = 3.0): 3 × 3.0 = 9.0.\n- Tổng tín chỉ: 3 + 3 + 3 + 3 = 12 tín chỉ.\n- Tổng điểm: 3.0 + 4.5 + 6.0 + 9.0 = 22.5 điểm.\n- GPA học kỳ = 22.5 / 12 = 1.88.",
            ["Quy đổi: D=1.0, D+=1.5, C=2.0, B=3.0", "Tổng tín chỉ: 12", "Tổng điểm: 22.5", "GPA học kỳ: 1.88"],
            ["1.88", "22.5", "12"]
        ),
        (
            "Học kỳ này em học 5 môn: Môn 1 (3 TC, điểm A), Môn 2 (3 TC, điểm B+), Môn 3 (3 TC, điểm B), Môn 4 (3 TC, điểm C+), Môn 5 (3 TC, điểm A). GPA đạt bao nhiêu?",
            CHUNKS_CTDT,
            "Tính điểm GPA:\n- Môn 1 (3 TC, A = 4.0): 12.0.\n- Môn 2 (3 TC, B+ = 3.5): 10.5.\n- Môn 3 (3 TC, B = 3.0): 9.0.\n- Môn 4 (3 TC, C+ = 2.5): 7.5.\n- Môn 5 (3 TC, A = 4.0): 12.0.\n- Tổng tín chỉ: 3 × 5 = 15 tín chỉ.\n- Tổng điểm: 12.0 + 10.5 + 9.0 + 7.5 + 12.0 = 51.0 điểm.\n- GPA học kỳ = 51.0 / 15 = 3.40.",
            ["Tổng số tín chỉ là 15", "Tổng điểm đạt 51.0", "GPA học kỳ là 3.40"],
            ["3.40", "51.0", "15"]
        ),
        (
            "Em học 5 môn: Môn 1 (3 TC, B), Môn 2 (3 TC, B), Môn 3 (4 TC, B+), Môn 4 (3 TC, C), Môn 5 (2 TC, A). Điểm GPA là bao nhiêu?",
            CHUNKS_CTDT,
            "Tính GPA học kỳ:\n- Môn 1 (3 TC, B = 3.0): 9.0.\n- Môn 2 (3 TC, B = 3.0): 9.0.\n- Môn 3 (4 TC, B+ = 3.5): 14.0.\n- Môn 4 (3 TC, C = 2.0): 6.0.\n- Môn 5 (2 TC, A = 4.0): 8.0.\n- Tổng tín chỉ: 3 + 3 + 4 + 3 + 2 = 15 tín chỉ.\n- Tổng điểm: 9.0 + 9.0 + 14.0 + 6.0 + 8.0 = 46.0 điểm.\n- GPA học kỳ = 46.0 / 15 = 3.07.",
            ["Tổng số tín chỉ: 15", "Tổng điểm: 46.0", "GPA học kỳ: 3.07"],
            ["3.07", "46.0", "15"]
        ),

        # 11-20: Có môn F rớt môn và quy đổi thang 10
        (
            "Kỳ này em học 4 môn: Môn 1 (3 TC, điểm A), Môn 2 (3 TC, điểm B), Môn 3 (4 TC, điểm F), Môn 4 (2 TC, điểm C). Tính GPA của em?",
            CHUNKS_CTDT,
            "Tính điểm GPA (môn F tính 0.0 điểm nhưng vẫn tính số tín chỉ vào mẫu số):\n- Môn 1 (3 TC, A = 4.0): 12.0.\n- Môn 2 (3 TC, B = 3.0): 9.0.\n- Môn 3 (4 TC, F = 0.0): 0.0.\n- Môn 4 (2 TC, C = 2.0): 4.0.\n- Tổng tín chỉ: 3 + 3 + 4 + 2 = 12 tín chỉ.\n- Tổng điểm: 12.0 + 9.0 + 0.0 + 4.0 = 25.0 điểm.\n- GPA học kỳ = 25.0 / 12 = 2.08.",
            ["Điểm F quy đổi thang 4 là 0.0 điểm", "Tín chỉ môn F vẫn tính vào tổng tín chỉ (12 TC)", "Tổng điểm quy đổi là 25.0", "GPA = 2.08"],
            ["2.08", "25.0", "12", "0.0"]
        ),
        (
            "Em học 3 môn tính điểm thang 10: Môn 1 (3 TC, điểm 8.8), Môn 2 (3 TC, điểm 8.2), Môn 3 (2 TC, điểm 6.8). GPA thang 4 của em là bao nhiêu?",
            CHUNKS_CTDT,
            "Quy đổi từ thang điểm 10 sang điểm chữ và thang 4 theo quy chế IUH:\n- Môn 1 (8.8 điểm): Điểm chữ A -> Thang 4 là 4.0 (3 TC × 4.0 = 12.0).\n- Môn 2 (8.2 điểm): Điểm chữ B+ -> Thang 4 là 3.5 (3 TC × 3.5 = 10.5).\n- Môn 3 (6.8 điểm): Điểm chữ C+ -> Thang 4 là 2.5 (2 TC × 2.5 = 5.0).\n- Tổng tín chỉ: 3 + 3 + 2 = 8 tín chỉ.\n- Tổng điểm: 12.0 + 10.5 + 5.0 = 27.5 điểm.\n- GPA học kỳ = 27.5 / 8 = 3.44.",
            ["8.8 quy đổi điểm A (4.0)", "8.2 quy đổi điểm B+ (3.5)", "6.8 quy đổi điểm C+ (2.5)", "Tổng tín chỉ: 8", "Tổng điểm: 27.5", "GPA thang 4: 3.44"],
            ["3.44", "27.5", "8", "4.0", "3.5", "2.5"]
        ),
        (
            "Em học 3 môn điểm thang 10: Môn 1 (3 TC, điểm 9.2), Môn 2 (3 TC, điểm 7.5), Môn 3 (4 TC, điểm 5.8). Tính GPA thang 4?",
            CHUNKS_CTDT,
            "Quy đổi sang thang điểm 4:\n- Môn 1 (9.2 điểm): Điểm A = 4.0 -> 3 × 4.0 = 12.0.\n- Môn 2 (7.5 điểm): Điểm B = 3.0 -> 3 × 3.0 = 9.0.\n- Môn 3 (5.8 điểm): Điểm C = 2.0 -> 4 × 2.0 = 8.0.\n- Tổng tín chỉ: 3 + 3 + 4 = 10 tín chỉ.\n- Tổng điểm: 12.0 + 9.0 + 8.0 = 29.0 điểm.\n- GPA học kỳ = 29.0 / 10 = 2.90.",
            ["9.2 = A (4.0), 7.5 = B (3.0), 5.8 = C (2.0)", "Tổng tín chỉ: 10", "Tổng điểm: 29.0", "GPA = 2.90"],
            ["2.90", "29.0", "10"]
        ),
        (
            "Em học 2 môn: Môn 1 (3 TC, điểm 8.0), Môn 2 (3 TC, điểm 7.0). GPA thang 4 của em là bao nhiêu?",
            CHUNKS_CTDT,
            "Quy đổi thang điểm 4:\n- Môn 1 (8.0 điểm): Điểm B+ = 3.5 -> 3 × 3.5 = 10.5.\n- Môn 2 (7.0 điểm): Điểm B = 3.0 -> 3 × 3.0 = 9.0.\n- Tổng tín chỉ: 3 + 3 = 6 tín chỉ.\n- Tổng điểm: 10.5 + 9.0 = 19.5 điểm.\n- GPA học kỳ = 19.5 / 6 = 3.25.",
            ["8.0 quy đổi B+ (3.5)", "7.0 quy đổi B (3.0)", "Tổng tín chỉ: 6", "Tổng điểm: 19.5", "GPA: 3.25"],
            ["3.25", "19.5", "6"]
        ),
        (
            "Em học 3 môn: Môn 1 (3 TC, điểm 5.2), Môn 2 (3 TC, điểm 4.5), Môn 3 (2 TC, điểm 7.2). Tính GPA thang 4?",
            CHUNKS_CTDT,
            "Quy đổi thang điểm 4:\n- Môn 1 (5.2 điểm): Điểm D+ = 1.5 -> 3 × 1.5 = 4.5.\n- Môn 2 (4.5 điểm): Điểm D = 1.0 -> 3 × 1.0 = 3.0.\n- Môn 3 (7.2 điểm): Điểm B = 3.0 -> 2 × 3.0 = 6.0.\n- Tổng tín chỉ: 3 + 3 + 2 = 8 tín chỉ.\n- Tổng điểm: 4.5 + 3.0 + 6.0 = 13.5 điểm.\n- GPA học kỳ = 13.5 / 8 = 1.69.",
            ["5.2 = D+ (1.5), 4.5 = D (1.0), 7.2 = B (3.0)", "Tổng tín chỉ: 8", "Tổng điểm: 13.5", "GPA = 1.69"],
            ["1.69", "13.5", "8"]
        ),
        (
            "Kỳ này em học 4 môn: Môn 1 (3 TC, điểm 8.6), Môn 2 (3 TC, điểm 8.1), Môn 3 (3 TC, điểm 7.8), Môn 4 (3 TC, điểm 6.7). GPA thang 4 là bao nhiêu?",
            CHUNKS_CTDT,
            "Quy đổi thang điểm 4:\n- Môn 1 (8.6): Điểm A = 4.0 -> 3 × 4.0 = 12.0.\n- Môn 2 (8.1): Điểm B+ = 3.5 -> 3 × 3.5 = 10.5.\n- Môn 3 (7.8): Điểm B = 3.0 -> 3 × 3.0 = 9.0.\n- Môn 4 (6.7): Điểm C+ = 2.5 -> 3 × 2.5 = 7.5.\n- Tổng số tín chỉ: 12 tín chỉ.\n- Tổng điểm: 12.0 + 10.5 + 9.0 + 7.5 = 39.0 điểm.\n- GPA học kỳ = 39.0 / 12 = 3.25.",
            ["8.6 = A (4.0), 8.1 = B+ (3.5), 7.8 = B (3.0), 6.7 = C+ (2.5)", "Tổng tín chỉ: 12", "Tổng điểm: 39.0", "GPA: 3.25"],
            ["3.25", "39.0", "12"]
        ),
        (
            "Em học 3 môn: Môn 1 (4 TC, điểm 8.5), Môn 2 (3 TC, điểm 8.5), Môn 3 (3 TC, điểm 8.5). GPA thang 4 của em là bao nhiêu?",
            CHUNKS_CTDT,
            "Cả 3 môn đều đạt điểm 8.5 (quy đổi điểm A = 4.0 thang 4). Tổng số tín chỉ là 4 + 3 + 3 = 10 tín chỉ. Tổng điểm là 10 × 4.0 = 40.0 điểm. GPA học kỳ = 40.0 / 10 = 4.00.",
            ["Điểm 8.5 quy đổi điểm A = 4.0", "Tổng tín chỉ là 10", "GPA tuyệt đối 4.00"],
            ["4.00", "40.0", "10"]
        ),
        (
            "Em học 2 môn: Môn 1 (3 TC, điểm 6.0), Môn 2 (3 TC, điểm 3.5 rớt môn). GPA của em là bao nhiêu?",
            CHUNKS_CTDT,
            "Quy đổi thang 4:\n- Môn 1 (6.0 điểm): Điểm C = 2.0 -> 3 × 2.0 = 6.0 điểm.\n- Môn 2 (3.5 điểm): Dưới 4.0 là điểm F = 0.0 -> 3 × 0.0 = 0.0 điểm.\n- Tổng số tín chỉ: 3 + 3 = 6 tín chỉ.\n- Tổng điểm: 6.0 + 0.0 = 6.0 điểm.\n- GPA học kỳ = 6.0 / 6 = 1.00.",
            ["6.0 = C (2.0), 3.5 = F (0.0)", "Tổng tín chỉ là 6", "Tổng điểm quy đổi là 6.0", "GPA = 1.00"],
            ["1.00", "6.0", "6", "0.0"]
        ),
        (
            "Em học 4 môn: Môn 1 (3 TC, điểm 9.0), Môn 2 (2 TC, điểm 8.0), Môn 3 (3 TC, điểm 7.0), Môn 4 (2 TC, điểm 5.0). GPA thang 4 là bao nhiêu?",
            CHUNKS_CTDT,
            "Quy đổi thang 4:\n- Môn 1 (9.0): Điểm A = 4.0 -> 3 × 4.0 = 12.0.\n- Môn 2 (8.0): Điểm B+ = 3.5 -> 2 × 3.5 = 7.0.\n- Môn 3 (7.0): Điểm B = 3.0 -> 3 × 3.0 = 9.0.\n- Môn 4 (5.0): Điểm D+ = 1.5 -> 2 × 1.5 = 3.0.\n- Tổng tín chỉ: 3 + 2 + 3 + 2 = 10 tín chỉ.\n- Tổng điểm: 12.0 + 7.0 + 9.0 + 3.0 = 31.0 điểm.\n- GPA học kỳ = 31.0 / 10 = 3.10.",
            ["Quy đổi: 9.0 = A (4.0), 8.0 = B+ (3.5), 7.0 = B (3.0), 5.0 = D+ (1.5)", "Tổng tín chỉ: 10", "Tổng điểm: 31.0", "GPA = 3.10"],
            ["3.10", "31.0", "10"]
        ),
        (
            "Kỳ này em học 5 môn: Môn 1 (3 TC, A), Môn 2 (3 TC, A), Môn 3 (3 TC, B+), Môn 4 (3 TC, B+), Môn 5 (2 TC, B). Tính GPA?",
            CHUNKS_CTDT,
            "Tính điểm GPA:\n- Môn 1 (3 TC, A = 4.0): 12.0.\n- Môn 2 (3 TC, A = 4.0): 12.0.\n- Môn 3 (3 TC, B+ = 3.5): 10.5.\n- Môn 4 (3 TC, B+ = 3.5): 10.5.\n- Môn 5 (2 TC, B = 3.0): 6.0.\n- Tổng số tín chỉ: 3 + 3 + 3 + 3 + 2 = 14 tín chỉ.\n- Tổng điểm: 12.0 + 12.0 + 10.5 + 10.5 + 6.0 = 51.0 điểm.\n- GPA học kỳ = 51.0 / 14 = 3.64.",
            ["Tổng tín chỉ: 14", "Tổng điểm tích lũy: 51.0", "GPA = 3.64"],
            ["3.64", "51.0", "14"]
        ),

        # 21-35: Học bổng khuyến khích học tập & điều kiện ràng buộc
        (
            "Em đạt GPA học kỳ 3.65, điểm rèn luyện 92 điểm, tích lũy 16 tín chỉ trong kỳ và không rớt môn nào. Em có được học bổng không và loại gì?",
            CHUNKS_CTDT,
            "Bạn ĐƯỢC NHẬN HỌC BỔNG LOẠI XUẤT SẮC.\nXét các điều kiện:\n1. Tín chỉ: 16 TC >= 14 TC (Thỏa).\n2. Không có môn F (Thỏa).\n3. Học lực: GPA 3.65 >= 3.60 (Đạt loại Xuất sắc).\n4. Rèn luyện: 92 điểm >= 90 điểm (Đạt loại Xuất sắc).\n-> Cả 2 tiêu chí học tập và rèn luyện đều đạt mức Xuất sắc nên bạn được xếp Học bổng Xuất sắc.",
            ["GPA 3.65 >= 3.60 đạt Xuất sắc", "Điểm rèn luyện 92 >= 90 đạt Xuất sắc", "Đủ 16 tín chỉ và không nợ môn", "Đạt Học bổng loại Xuất sắc"],
            ["3.65", "92", "16", "XUAT_SAC"]
        ),
        (
            "Em đạt GPA 3.82, tích lũy 15 tín chỉ, không nợ môn, nhưng điểm rèn luyện của em chỉ được 82 điểm. Em được học bổng loại gì?",
            CHUNKS_CTDT,
            "Bạn ĐƯỢC NHẬN HỌC BỔNG LOẠI GIỎI (bị hạ từ Xuất sắc xuống Giỏi do điểm rèn luyện).\nXét điều kiện:\n- GPA 3.82 đạt mức Xuất sắc (>= 3.60).\n- Điểm rèn luyện 82 thuộc loại Tốt (80 - 89 điểm), chưa đạt mức Xuất sắc (>= 90).\n- Quy chế quy định mức học bổng xét theo mức thấp hơn giữa học lực và điểm rèn luyện. Do đó bạn đạt Học bổng loại Giỏi.",
            ["GPA 3.82 thuộc mức Xuất sắc", "Điểm rèn luyện 82 chỉ đạt loại Tốt", "Bị khống chế mức học bổng loại Giỏi"],
            ["3.82", "82", "15", "GIOI"]
        ),
        (
            "Em đạt GPA 3.45, điểm rèn luyện 88 điểm, học 15 tín chỉ, không có môn F. Em đủ điều kiện nhận học bổng loại gì?",
            CHUNKS_CTDT,
            "Bạn ĐƯỢC NHẬN HỌC BỔNG LOẠI GIỎI.\nXét điều kiện:\n1. Số tín chỉ: 15 >= 14 (Thỏa).\n2. Không rớt môn (Thỏa).\n3. Học lực: GPA 3.45 nằm trong khoảng 3.20 đến 3.59 (Loại Giỏi).\n4. Rèn luyện: 88 điểm nằm trong khoảng 80 đến 89 điểm (Loại Tốt).\n-> Cả hai tiêu chí đồng hạng Giỏi nên bạn nhận Học bổng loại Giỏi.",
            ["GPA 3.45 đạt loại Giỏi (3.20 - 3.59)", "Điểm rèn luyện 88 đạt loại Tốt (80 - 89)", "Xếp Học bổng loại Giỏi"],
            ["3.45", "88", "15", "GIOI"]
        ),
        (
            "Em có điểm GPA 3.50, học 16 tín chỉ, không nợ môn, nhưng điểm rèn luyện là 75 điểm. Em được học bổng loại gì?",
            CHUNKS_CTDT,
            "Bạn ĐƯỢC NHẬN HỌC BỔNG LOẠI KHÁ (bị hạ xuống Khá do điểm rèn luyện).\n- Học lực GPA 3.50 đạt loại Giỏi.\n- Điểm rèn luyện 75 điểm chỉ đạt loại Khá (65 - 79 điểm).\n- Quy chế lấy theo mức thấp hơn nên mức học bổng được hưởng là Học bổng loại Khá.",
            ["GPA 3.50 đạt Giỏi", "Điểm rèn luyện 75 chỉ đạt Khá (65-79)", "Xếp Học bổng loại Khá"],
            ["3.50", "75", "16", "KHA"]
        ),
        (
            "Kỳ này em đạt GPA 3.70, rèn luyện 95 điểm, đăng ký 16 tín chỉ nhưng có 1 môn 1 tín chỉ bị điểm F. Em có được xét học bổng không?",
            CHUNKS_CTDT,
            "KHÔNG ĐƯỢC XÉT HỌC BỔNG.\nTheo quy chế học bổng khuyến khích học tập tại IUH, một trong những điều kiện tiên quyết bắt buộc là sinh viên không được có bất kỳ học phần nào bị điểm F (kể cả môn 1 tín chỉ) trong học kỳ xét học bổng. Do đó dù GPA và ĐRL rất cao, bạn vẫn bị loại khỏi danh sách xét học bổng.",
            ["Có môn điểm F trong học kỳ", "Vi phạm điều kiện tiên quyết xét học bổng", "Kết luận: Không được xét học bổng"],
            ["3.70", "95", "16", "1", "KHONG"]
        ),
        (
            "Em đạt GPA 3.65, điểm rèn luyện 92, không có môn F, nhưng kỳ này em chỉ đăng ký 12 tín chỉ. Em có được nhận học bổng không?",
            CHUNKS_CTDT,
            "KHÔNG ĐƯỢC XÉT HỌC BỔNG.\nĐiều kiện xét học bổng khuyến khích học tập yêu cầu sinh viên phải đăng ký học tối thiểu 14 tín chỉ trong học kỳ chính. Bạn chỉ học 12 tín chỉ nên không đủ điều kiện tối thiểu về khối lượng học tập để xét học bổng.",
            ["Chỉ đăng ký 12 tín chỉ", "Khối lượng học tập tối thiểu để xét học bổng là 14 tín chỉ", "Kết luận: Không được xét học bổng"],
            ["3.65", "92", "12", "14", "KHONG"]
        ),
        (
            "Em đạt GPA 2.85, điểm rèn luyện 78 điểm, học 15 tín chỉ và không nợ môn. Em có được học bổng loại Khá không?",
            CHUNKS_CTDT,
            "Bạn ĐƯỢC NHẬN HỌC BỔNG LOẠI KHÁ.\n- GPA 2.85 nằm trong khoảng 2.50 đến 3.19 (Loại Khá).\n- Điểm rèn luyện 78 điểm nằm trong khoảng 65 đến 79 điểm (Loại Khá).\n- Tín chỉ 15 >= 14 và không nợ môn.\n-> Bạn đủ điều kiện nhận Học bổng loại Khá (nếu quỹ học bổng của khoa còn tiêu chuẩn phân bổ).",
            ["GPA 2.85 đạt mức Khá (2.50 - 3.19)", "Điểm rèn luyện 78 đạt loại Khá", "Đủ điều kiện xét Học bổng loại Khá"],
            ["2.85", "78", "15", "KHA"]
        ),
        (
            "Em học kỳ hè đăng ký 10 tín chỉ, đạt GPA 3.90 và điểm rèn luyện 95. Kỳ hè có được xét học bổng khuyến khích không?",
            CHUNKS_CTDT,
            "KHÔNG ĐƯỢC XÉT HỌC BỔNG.\nTheo quy chế đào tạo tín chỉ tại IUH, học kỳ hè (học kỳ phụ) chỉ nhằm mục đích giúp sinh viên học lại, học cải thiện hoặc học vượt tiến độ. Nhà trường chỉ xét cấp học bổng khuyến khích học tập cho 2 học kỳ chính (học kỳ 1 và học kỳ 2), KHÔNG xét học bổng cho học kỳ hè.",
            ["Học kỳ hè là học kỳ phụ", "Chỉ xét học bổng khuyến khích học tập cho 2 học kỳ chính", "Học kỳ hè không thuộc diện xét học bổng"],
            ["3.90", "95", "10", "KHONG"]
        ),
        (
            "Sinh viên năm 1 học kỳ 1 đăng ký 15 tín chỉ, đạt GPA 3.30 và điểm rèn luyện 82. Sinh viên có được học bổng không?",
            CHUNKS_CTDT,
            "Có được xét học bổng. Sinh viên năm thứ nhất ở học kỳ 1 hoàn toàn được tham gia xét học bổng khuyến khích học tập như các khóa khác. Với GPA 3.30 (Giỏi), ĐRL 82 (Tốt) và 15 tín chỉ, sinh viên đủ điều kiện nhận Học bổng loại Giỏi của học kỳ 1.",
            ["Sinh viên năm 1 học kỳ 1 được xét học bổng bình thường", "GPA 3.30 và ĐRL 82 đạt Học bổng loại Giỏi", "Số tín chỉ 15 đạt yêu cầu"],
            ["3.30", "82", "15", "GIOI"]
        ),
        (
            "Em đạt GPA 3.15 và điểm rèn luyện 88 điểm. Mức học bổng của em là loại gì?",
            CHUNKS_CTDT,
            "Bạn được xét Học bổng loại Khá (bị khống chế bởi GPA).\n- GPA 3.15 nằm trong mức 2.50 - 3.19 (Khá).\n- Điểm rèn luyện 88 điểm đạt mức Tốt (80 - 89).\n- Xét theo mức thấp hơn giữa học lực và rèn luyện, bạn được xếp Học bổng loại Khá.",
            ["GPA 3.15 thuộc loại Khá", "ĐRL 88 đạt loại Tốt", "Xếp theo mức thấp hơn: Học bổng loại Khá"],
            ["3.15", "88", "KHA"]
        ),

        # 36-45: Cảnh báo học tập & buộc thôi học
        (
            "Sinh viên năm 1 học kỳ 1 đăng ký 16 tín chỉ nhưng bị rớt 9 tín chỉ. Sinh viên có bị cảnh báo học tập không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nTheo quy chế IUH, sinh viên bị cảnh báo nếu tổng số tín chỉ không đạt trong học kỳ vượt quá 50% khối lượng đã đăng ký.\n- Tỷ lệ tín chỉ rớt: 9 / 16 = 56.25% > 50%.\n- Do vượt quá 50%, sinh viên bị nhận cảnh báo kết quả học tập lần 1.",
            ["Rớt 9 trên 16 tín chỉ = 56.25%", "Vượt quá 50% số tín chỉ đăng ký trong kỳ", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["9", "16", "56.25", "50", "CANH_BAO"]
        ),
        (
            "Sinh viên năm 1 học kỳ 1 đạt điểm trung bình học kỳ ĐTBCHK là 0.72. Sinh viên có bị cảnh báo học vụ không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nQuy định nêu rõ: Đối với học kỳ đầu của khóa học, sinh viên bị cảnh báo kết quả học tập nếu ĐTBCHK đạt dưới 0.80 theo thang điểm 4. Với ĐTBCHK = 0.72 (< 0.80), sinh viên thuộc diện bị cảnh báo học vụ.",
            ["Học kỳ đầu khóa học ngưỡng cảnh báo là ĐTBCHK < 0.80", "Điểm đạt 0.72 < 0.80", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["0.72", "0.80", "CANH_BAO"]
        ),
        (
            "Sinh viên học kỳ 2 khóa học đạt ĐTBCHK là 0.95. Sinh viên có bị cảnh báo học vụ không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nQuy định đối với các học kỳ tiếp theo (từ học kỳ 2 trở đi): Sinh viên sẽ bị cảnh báo nếu ĐTBCHK đạt dưới 1.00 (thang 4). Với kết quả 0.95 (< 1.00), sinh viên bị cảnh báo học tập.",
            ["Học kỳ tiếp theo ngưỡng cảnh báo là ĐTBCHK < 1.00", "Điểm đạt 0.95 < 1.00", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["0.95", "1.00", "CANH_BAO"]
        ),
        (
            "Sinh viên trình độ năm thứ nhất có điểm tích lũy ĐTBCTL kết thúc năm học là 1.15. Sinh viên có bị cảnh báo không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nQuy chế quy định sinh viên trình độ năm thứ nhất bị cảnh báo nếu ĐTBCTL đạt dưới 1.20 theo thang điểm 4. Với ĐTBCTL = 1.15 (< 1.20), sinh viên nhận cảnh báo học tập.",
            ["Sinh viên năm 1 ngưỡng cảnh báo tích lũy là ĐTBCTL < 1.20", "Điểm tích lũy 1.15 < 1.20", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["1.15", "1.20", "CANH_BAO"]
        ),
        (
            "Sinh viên năm thứ hai có ĐTBCTL là 1.35. Sinh viên có bị cảnh báo học tập không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nĐối với sinh viên trình độ năm thứ hai, ngưỡng cảnh báo tích lũy là ĐTBCTL đạt dưới 1.40 (thang 4). Điểm tích lũy 1.35 (< 1.40) khiến sinh viên bị cảnh báo học tập.",
            ["Sinh viên năm 2 ngưỡng cảnh báo tích lũy là ĐTBCTL < 1.40", "Điểm tích lũy 1.35 < 1.40", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["1.35", "1.40", "CANH_BAO"]
        ),
        (
            "Sinh viên năm thứ ba có ĐTBCTL là 1.50. Sinh viên có bị cảnh báo học vụ không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nĐối với sinh viên trình độ năm thứ ba, ngưỡng cảnh báo tích lũy là ĐTBCTL dưới 1.60 theo thang 4. Kết quả 1.50 (< 1.60) thuộc diện bị cảnh báo kết quả học tập.",
            ["Sinh viên năm 3 ngưỡng cảnh báo tích lũy là ĐTBCTL < 1.60", "Điểm tích lũy 1.50 < 1.60", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["1.50", "1.60", "CANH_BAO"]
        ),
        (
            "Sinh viên năm thứ tư có ĐTBCTL là 1.72. Sinh viên có bị cảnh báo học tập không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nĐối với sinh viên trình độ các năm tiếp theo và cuối khóa (năm thứ tư), ngưỡng cảnh báo tích lũy là ĐTBCTL dưới 1.80 theo thang điểm 4. Với kết quả 1.72 (< 1.80), sinh viên bị cảnh báo học vụ.",
            ["Sinh viên năm 4/cuối khóa ngưỡng cảnh báo tích lũy là ĐTBCTL < 1.80", "Điểm tích lũy 1.72 < 1.80", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["1.72", "1.80", "CANH_BAO"]
        ),
        (
            "Sinh viên nợ đọng từ đầu khóa học tổng cộng 26 tín chỉ chưa trả. Sinh viên có bị cảnh báo học tập không?",
            CHUNKS_CANHBAO,
            "CÓ, SINH VIÊN BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.\nQuy chế quy định rõ sinh viên sẽ bị cảnh báo kết quả học tập nếu tổng số tín chỉ nợ đọng từ đầu khóa học vượt quá 24 tín chỉ. Với 26 tín chỉ nợ đọng (> 24 TC), sinh viên bị xử lý cảnh báo học vụ.",
            ["Tổng số tín chỉ nợ đọng vượt quá 24 tín chỉ", "Nợ 26 tín chỉ > 24 tín chỉ", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["26", "24", "CANH_BAO"]
        ),
        (
            "Sinh viên đã bị cảnh báo kết quả học tập 2 học kỳ liên tiếp trước đó, học kỳ này tiếp tục bị cảnh báo lần thứ ba. Hậu quả là gì?",
            CHUNKS_CANHBAO,
            "SINH VIÊN SẼ BỊ BUỘC THÔI HỌC.\nTheo quy chế đào tạo IUH: Sinh viên sẽ bị xem xét và ra quyết định buộc thôi học nếu có số lần cảnh báo kết quả học tập vượt quá 2 lần liên tiếp (tức bị cảnh báo liên tục 3 học kỳ).",
            ["Cảnh báo học tập vượt quá 2 lần liên tiếp", "Bị cảnh báo 3 học kỳ liên tiếp", "Kết luận: Ra quyết định buộc thôi học"],
            ["2", "3", "BUOC_THOI_HOC"]
        ),
        (
            "Sinh viên tự ý bỏ học liên tiếp 2 học kỳ chính mà không nộp đơn xin nghỉ tạm thời. Hậu quả xử lý như thế nào?",
            CHUNKS_CANHBAO,
            "SINH VIÊN SẼ BỊ BUỘC THÔI HỌC.\nQuy chế buộc thôi học tại IUH quy định: Sinh viên tự ý bỏ học 2 học kỳ liên tiếp sẽ bị Nhà trường xem xét và ra quyết định buộc thôi học.",
            ["Tự ý bỏ học 2 học kỳ liên tiếp", "Không có đơn và quyết định nghỉ học tạm thời", "Kết luận: Ra quyết định buộc thôi học"],
            ["2", "BUOC_THOI_HOC"]
        ),

        # 46-50: Tính toán CPA tích lũy cải thiện điểm & Học phí
        (
            "Trước học kỳ này, em tích lũy 30 tín chỉ với CPA 2.40. Kỳ này em học cải thiện 1 môn 3 tín chỉ từ điểm D (1.0) lên điểm A (4.0). Tính CPA mới?",
            CHUNKS_CTDT,
            "Cách tính điểm tích lũy CPA mới sau khi học cải thiện:\n1. Tổng điểm tích lũy ban đầu: 30 TC × 2.40 = 72.0 điểm.\n2. Do học cải thiện, tổng số tín chỉ tích lũy KHÔNG tăng thêm (vẫn là 30 TC).\n3. Số điểm tăng thêm từ môn cải thiện: 3 TC × (4.0 - 1.0) = 3 × 3.0 = 9.0 điểm.\n4. Tổng điểm tích lũy mới: 72.0 + 9.0 = 81.0 điểm.\n5. CPA mới = 81.0 / 30 = 2.70.",
            ["Tổng điểm ban đầu: 72.0", "Số điểm tăng thêm do cải thiện: 9.0", "Tổng điểm mới: 81.0", "CPA mới: 2.70"],
            ["2.70", "81.0", "30", "9.0", "72.0"]
        ),
        (
            "Em tích lũy 40 tín chỉ với CPA 2.20. Kỳ này em học cải thiện 1 môn 4 tín chỉ từ điểm F (0.0) lên điểm B+ (3.5). Tính CPA mới và tổng tín chỉ tích lũy?",
            CHUNKS_CTDT,
            "Cách tính CPA mới:\n1. Điểm F ban đầu không mang lại tín chỉ tích lũy. Khi học đạt điểm B+ (3.5), bạn tích lũy thêm 4 TC. Tổng tín chỉ tích lũy mới = 40 + 4 = 44 tín chỉ.\n2. Tổng điểm cũ: 40 × 2.20 = 88.0 điểm.\n3. Điểm cộng thêm từ môn B+: 4 TC × 3.5 = 14.0 điểm.\n4. Tổng điểm mới = 88.0 + 14.0 = 102.0 điểm.\n5. CPA mới = 102.0 / 44 = 2.32.",
            ["Tín chỉ mới: 44", "Tổng điểm mới: 102.0", "CPA mới: 2.32"],
            ["2.32", "102.0", "44", "40", "14.0"]
        ),
        (
            "Em tích lũy 60 tín chỉ với CPA 3.10. Học kỳ này em học thêm 15 tín chỉ mới đạt GPA 3.50. Tính CPA tích lũy tổng thể mới của em?",
            CHUNKS_CTDT,
            "Cách tính CPA tích lũy mới:\n1. Điểm tích lũy cũ: 60 × 3.10 = 186.0 điểm.\n2. Điểm học kỳ mới: 15 × 3.50 = 52.5 điểm.\n3. Tổng số tín chỉ tích lũy mới: 60 + 15 = 75 tín chỉ.\n4. Tổng điểm tích lũy mới: 186.0 + 52.5 = 238.5 điểm.\n5. CPA mới = 238.5 / 75 = 3.18.",
            ["Tổng tín chỉ mới: 75", "Tổng điểm mới: 238.5", "CPA tích lũy mới: 3.18"],
            ["3.18", "238.5", "75", "186.0", "52.5"]
        ),
        (
            "Học kỳ này em đăng ký 15 tín chỉ gồm 12 tín chỉ lý thuyết và 3 tín chỉ thực hành. Đơn giá 650.000đ/TC lý thuyết và 850.000đ/TC thực hành. Tổng học phí là bao nhiêu?",
            CHUNKS_HOCPHI,
            "Cách tính tổng học phí:\n- Học phí lý thuyết: 12 TC × 650.000 đ = 7.800.000 VNĐ.\n- Học phí thực hành: 3 TC × 850.000 đ = 2.550.000 VNĐ.\n- Tổng học phí phải nộp: 7.800.000 + 2.550.000 = 10.350.000 VNĐ.",
            ["Học phí lý thuyết: 7.800.000 VNĐ", "Học phí thực hành: 2.550.000 VNĐ", "Tổng học phí: 10.350.000 VNĐ"],
            ["10.350.000", "7.800.000", "2.550.000", "12", "3"]
        ),
        (
            "Em thuộc diện được giảm 70% học phí theo quy định. Tổng học phí kỳ này của em là 10.000.000 VNĐ. Số tiền em thực tế phải đóng là bao nhiêu?",
            CHUNKS_HOCPHI,
            "Cách tính số tiền học phí thực đóng:\n- Mức miễn giảm: 70% của 10.000.000 VNĐ = 7.000.000 VNĐ.\n- Số tiền thực tế sinh viên phải nộp: 10.000.000 - 7.000.000 = 3.000.000 VNĐ (tương đương 30%).",
            ["Mức giảm 70% tương đương 7.000.000 VNĐ", "Số tiền thực đóng là 3.000.000 VNĐ (30%)"],
            ["3.000.000", "7.000.000", "10.000.000", "70", "30"]
        ),
        (
            "Em đã đóng học phí 8.000.000 VNĐ nhưng có quyết định tạm dừng học tập trước ngày khai giảng. Số tiền học phí em được rút lại là bao nhiêu?",
            CHUNKS_HOCPHI,
            "Cách tính hoàn trả học phí khi tạm dừng học tập:\nTheo quy định của IUH, sinh viên có quyết định nghỉ học tạm thời trước ngày khai giảng chính thức của học kỳ được giải quyết rút 100% học phí đã nộp.\nDo đó số tiền bạn được rút lại là 100% của 8.000.000 VNĐ = 8.000.000 VNĐ.",
            ["Nghỉ tạm thời trước ngày khai giảng được hoàn 100% học phí", "Số tiền được rút lại là 8.000.000 VNĐ"],
            ["8.000.000", "100"]
        ),
        (
            "Sinh viên nộp đơn xin nghỉ học tạm thời sau ngày khai giảng 1 tuần (trong vòng 2 tuần đầu học kỳ). Với học phí đã đóng là 9.000.000 VNĐ, số tiền được rút là bao nhiêu?",
            CHUNKS_HOCPHI,
            "Theo quy định tài chính học vụ IUH, sinh viên có quyết định tạm dừng học tập trong vòng 2 tuần đầu kể từ ngày khai giảng được xem xét giải quyết rút 50% số học phí đã nộp.\nSố tiền được rút lại là 50% của 9.000.000 VNĐ = 4.500.000 VNĐ.",
            ["Tạm dừng trong 2 tuần đầu được giải quyết rút 50% học phí", "Số tiền rút lại là 4.500.000 VNĐ"],
            ["4.500.000", "9.000.000", "50", "2"]
        ),
        (
            "Em học 6 môn: Môn 1 (3 TC, A), Môn 2 (3 TC, B+), Môn 3 (2 TC, A), Môn 4 (2 TC, B), Môn 5 (3 TC, C+), Môn 6 (2 TC, B+). GPA là bao nhiêu?",
            CHUNKS_CTDT,
            "Tính điểm GPA học kỳ:\n- Môn 1 (3 TC, A = 4.0): 12.0.\n- Môn 2 (3 TC, B+ = 3.5): 10.5.\n- Môn 3 (2 TC, A = 4.0): 8.0.\n- Môn 4 (2 TC, B = 3.0): 6.0.\n- Môn 5 (3 TC, C+ = 2.5): 7.5.\n- Môn 6 (2 TC, B+ = 3.5): 7.0.\n- Tổng tín chỉ: 3 + 3 + 2 + 2 + 3 + 2 = 15 tín chỉ.\n- Tổng điểm: 12.0 + 10.5 + 8.0 + 6.0 + 7.5 + 7.0 = 51.0 điểm.\n- GPA học kỳ = 51.0 / 15 = 3.40.",
            ["Tổng số tín chỉ là 15", "Tổng điểm tích lũy học kỳ là 51.0", "GPA học kỳ đạt 3.40"],
            ["3.40", "51.0", "15"]
        ),
        (
            "Em học cải thiện 2 môn cùng lúc: Môn A (3 TC từ F=0.0 lên A=4.0) và Môn B (3 TC từ C=2.0 lên A=4.0). Tổng điểm tích lũy của em tăng thêm bao nhiêu điểm?",
            CHUNKS_CTDT,
            "Cách tính số điểm tích lũy tăng thêm do học cải thiện:\n- Môn A (3 TC): Điểm mới tăng từ 0.0 lên 4.0 -> Tăng 3 TC × (4.0 - 0.0) = 12.0 điểm.\n- Môn B (3 TC): Điểm mới tăng từ 2.0 lên 4.0 -> Tăng 3 TC × (4.0 - 2.0) = 3 × 2.0 = 6.0 điểm.\n- Tổng số điểm tích lũy tăng thêm = 12.0 + 6.0 = 18.0 điểm.",
            ["Môn A tăng thêm 12.0 điểm", "Môn B tăng thêm 6.0 điểm", "Tổng số điểm tích lũy tăng thêm là 18.0 điểm"],
            ["18.0", "12.0", "6.0", "3"]
        ),
        (
            "Hiện tại em tích lũy 50 tín chỉ có CPA là 2.80 (được 140 điểm). Chương trình của em là 140 tín chỉ. Để đạt tốt nghiệp loại Giỏi (CPA >= 3.20), GPA trung bình trong 90 tín chỉ còn lại tối thiểu là bao nhiêu?",
            CHUNKS_CTDT,
            "Cách tính điểm GPA mục tiêu cần đạt:\n1. Tổng điểm cần có khi tốt nghiệp 140 TC loại Giỏi (CPA >= 3.20): 140 × 3.20 = 448.0 điểm.\n2. Tổng điểm hiện có sau 50 TC: 50 × 2.80 = 140.0 điểm.\n3. Số điểm còn thiếu cần bù đắp trong 90 TC còn lại: 448.0 - 140.0 = 308.0 điểm.\n4. Điểm GPA trung bình tối thiểu trong 90 TC còn lại = 308.0 / 90 = 3.42.",
            ["Tổng điểm cần đạt khi tốt nghiệp 140 TC loại Giỏi: 448.0 điểm", "Tổng điểm hiện tại: 140.0 điểm", "Số điểm cần thêm trong 90 TC: 308.0 điểm", "GPA trung bình yêu cầu trong 90 TC còn lại: tối thiểu 3.42"],
            ["3.42", "308.0", "448.0", "140.0", "90", "50", "140"]
        )
    ]

    for idx, (q, chunks, ans, facts, nums) in enumerate(specs, start=61):
        sample_id = f"IUH_EVAL_{idx:03d}"
        samples.append({
            "id": sample_id,
            "subset": "ARITHMETIC_REASONING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    return samples
