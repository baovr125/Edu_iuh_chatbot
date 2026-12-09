#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Engine 2: Deterministic Academic Math Solver
============================================
Tạo lập 70 mẫu toán học vụ sinh viên IUH hoàn toàn tự động bằng thuật toán tổ hợp:
- Dạng 1: Tính điểm trung bình học kỳ GPA theo thang điểm chữ và trọng số tín chỉ.
- Dạng 2: Tính điểm trung bình tích lũy CPA sau khi học cải thiện điểm/học lại môn rớt.
- Dạng 3: Đánh giá tiêu chí cảnh báo kết quả học tập / buộc thôi học theo năm đào tạo.
- Dạng 4: Xét duyệt phân hạng học bổng khuyến khích học tập (Xuất sắc, Giỏi, Khá, Không đạt).
- Dạng 5: Tính toán định mức học phí và mức miễn giảm chính sách theo số tín chỉ.

Tất cả các đáp án đều có trường 'expected_numeric_values' chứa các con số đáp án chính xác tuyệt đối
được giải bằng Python arithmetic để phục vụ chấm tự động (Deterministic Math Evaluation).
"""

import os
from typing import Dict, List, Any, Tuple

# Chunks quy chế tính điểm và học phí tại IUH
CHUNKS_MATH = [
    "b5cb5496738fb65ebb2da3287adac6dd",
    "7c56f42133c7a7aee609ab96cd96efeb",
]
CHUNKS_HOCPHI = [
    "e249554e906426c23f319c267f478123",
    "ce1de629825b018124293c2874107d72",
    "249bd54f552cf8b3ba1d67f8800e0348",
]
CHUNKS_CANHBAO = [
    "b9ace7460fbb3af2ef0151017432169a",
    "f8a105f5359c71d785fd496c21cd6fcd",
]

GRADE_MAP = {
    "A": 4.0,
    "B+": 3.5,
    "B": 3.0,
    "C+": 2.5,
    "C": 2.0,
    "D+": 1.5,
    "D": 1.0,
    "F": 0.0,
}


def get_engine2_arithmetic_samples() -> List[Dict[str, Any]]:
    """Tạo 70 mẫu bài toán học vụ hoàn chỉnh."""
    samples = []

    # =========================================================================
    # DẠNG 1: TÍNH ĐIỂM GPA HỌC KỲ (20 mẫu)
    # =========================================================================
    gpa_courses_configs = [
        [("Toán cao cấp 1", 3, "A"), ("Vật lý đại cương", 2, "B+"), ("Nhập môn Tin học", 3, "A"), ("Tiếng Anh 1", 3, "B")],
        [("Xác suất thống kê", 3, "B+"), ("Kỹ thuật lập trình", 3, "A"), ("Đại số tuyến tính", 2, "C+"), ("Pháp luật đại cương", 2, "A"), ("GDTC 1", 2, "B")],
        [("Cấu trúc dữ liệu", 4, "A"), ("Kiến trúc máy tính", 3, "B"), ("Cơ sở dữ liệu", 3, "B+"), ("Mạng máy tính", 3, "A")],
        [("Hệ điều hành", 3, "C+"), ("Lập trình Hướng đối tượng", 3, "A"), ("Toán rời rạc", 3, "B"), ("Tiếng Anh 2", 3, "B+"), ("Kỹ năng mềm", 2, "A")],
        [("Công nghệ phần mềm", 3, "A"), ("An toàn thông tin", 3, "B+"), ("Lập trình Web", 3, "A"), ("Trí tuệ nhân tạo", 3, "B"), ("Thực tập cơ sở", 2, "A")],
        [("Phân tích thiết kế hệ thống", 3, "B"), ("Học máy", 3, "A"), ("Lập trình Di động", 3, "B+"), ("Tiếng Anh chuyên ngành", 2, "C+"), ("GDQP 1", 3, "A")],
        [("Xử lý ảnh", 3, "A"), ("Điện toán đám mây", 3, "A"), ("Phát triển ứng dụng .NET", 4, "B+"), ("Đồ án môn học", 2, "A")],
        [("Lý thuyết thông tin", 2, "B+"), ("Hệ quản trị CSDL", 3, "B"), ("Lập trình Java nâng cao", 3, "A"), ("Thực hành mạng", 2, "B+"), ("Chính trị học", 2, "B")],
        [("Phân tích dữ liệu lớn", 3, "A"), ("Hệ thống nhúng", 3, "C+"), ("Đồ án chuyên ngành", 3, "A"), ("Thực tập doanh nghiệp", 4, "A")],
        [("Bảo mật ứng dụng", 3, "B+"), ("Khai phá dữ liệu", 3, "A"), ("Kiểm thử phần mềm", 3, "B"), ("Quản lý dự án CNTT", 2, "A"), ("Khởi nghiệp", 2, "B+")],
        [("Tư tưởng Hồ Chí Minh", 2, "A"), ("Lịch sử Đảng", 2, "B+"), ("Tiếng Anh 3", 3, "B"), ("Đồ án tốt nghiệp 1", 3, "A"), ("Thực tập tốt nghiệp", 5, "A")],
        [("Toán cho khoa học máy tính", 3, "B+"), ("Thiết kế Web", 3, "C"), ("Lập trình Python", 2, "A"), ("Tiếng Anh 1", 3, "A"), ("Kỹ năng giao tiếp", 2, "B+")],
        [("Kỹ thuật vi xử lý", 3, "C+"), ("Truyền số liệu", 3, "B"), ("Thiết kế mạch logic", 3, "B+"), ("Thực hành điện tử", 2, "A"), ("Toán cao cấp 2", 3, "C+")],
        [("Học sâu", 3, "A"), ("Thị giác máy tính", 3, "A"), ("Tương tác người máy", 3, "B+"), ("Xử lý ngôn ngữ tự nhiên", 3, "A")],
        [("Quản trị hệ thống Linux", 2, "A"), ("Công nghệ Java", 3, "B+"), ("Đồ án lập trình", 2, "A"), ("Cơ sở an ninh mạng", 3, "B"), ("Kinh tế chính trị", 2, "B+")],
        [("Lập trình Web front-end", 3, "B+"), ("Lập trình Web back-end", 3, "A"), ("Kiến trúc phần mềm", 3, "A"), ("Cơ sở trí tuệ nhân tạo", 3, "B+")],
        [("Phát triển Game", 3, "B"), ("Đồ họa máy tính", 3, "B+"), ("Thiết kế cơ sở dữ liệu", 3, "A"), ("Toán ứng dụng", 2, "C+"), ("Chủ nghĩa xã hội khoa học", 2, "A")],
        [("Hệ thống thông tin quản lý", 3, "A"), ("Thương mại điện tử", 3, "A"), ("Marketing số", 2, "B+"), ("Quản trị cơ sở dữ liệu", 3, "B+"), ("Kỹ năng làm việc nhóm", 2, "A")],
        [("Internet of Things", 3, "A"), ("Điện toán phân tán", 3, "B+"), ("An ninh mạng nâng cao", 3, "A"), ("Chuyên đề công nghệ mới", 2, "A")],
        [("Xử lý tín hiệu số", 3, "B"), ("Lý thuyết điều khiển", 3, "B+"), ("Viễn thám", 2, "A"), ("Đồ án tích hợp", 3, "A"), ("Tiếng Anh giao tiếp", 2, "B+")]
    ]

    for i, courses in enumerate(gpa_courses_configs, start=1):
        total_tc = sum(tc for _, tc, _ in courses)
        total_pts = sum(tc * GRADE_MAP[g] for _, tc, g in courses)
        gpa = round(total_pts / total_tc, 2)

        desc_list = [f"{c} ({tc} tín chỉ, điểm {g})" for c, tc, g in courses]
        calc_lines = [
            f"- {c} ({tc} TC, {g} = {GRADE_MAP[g]}): {tc} × {GRADE_MAP[g]} = {tc * GRADE_MAP[g]:.1f} điểm"
            for c, tc, g in courses
        ]

        q = f"Kỳ này em học các môn: {', '.join(desc_list)}. Hãy tính tổng số tín chỉ, tổng điểm quy đổi thang 4 và GPA học kỳ của em?"
        ans = (
            f"Cách tính điểm GPA học kỳ theo Quy chế đào tạo IUH:\n"
            + "\n".join(calc_lines)
            + f"\n- Tổng số tín chỉ đăng ký: {total_tc} tín chỉ."
            + f"\n- Tổng điểm quy đổi hệ 4: {total_pts:.1f} điểm."
            + f"\n- Điểm GPA học kỳ = {total_pts:.1f} / {total_tc} = {gpa:.2f}."
        )
        facts = [
            f"Tổng số tín chỉ học kỳ là {total_tc}",
            f"Tổng điểm quy đổi thang 4 là {total_pts:.1f}",
            f"GPA học kỳ đạt {gpa:.2f}",
        ]
        nums = [f"{gpa:.2f}", f"{total_pts:.1f}", str(total_tc)]

        samples.append({
            "subset": "ARITHMETIC_REASONING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": CHUNKS_MATH,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    # =========================================================================
    # DẠNG 2: TÍNH ĐIỂM CPA SAU KHI CẢI THIỆN ĐIỂM (15 mẫu)
    # =========================================================================
    cpa_retake_configs = [
        (60, 2.40, [(3, "D", "B+")]),
        (75, 2.20, [(3, "D", "A"), (2, "D+", "B+")]),
        (90, 2.65, [(4, "C", "A")]),
        (105, 2.70, [(3, "F", "B"), (3, "D", "A")]),
        (50, 2.10, [(3, "D", "A"), (3, "D+", "A")]),
        (80, 2.95, [(2, "C+", "A"), (3, "C", "B+")]),
        (110, 3.15, [(3, "B", "A")]),
        (45, 1.90, [(3, "D", "B+"), (2, "F", "B")]),
        (70, 2.35, [(3, "D", "A"), (4, "D+", "B+")]),
        (85, 2.80, [(3, "C", "A"), (3, "C+", "A")]),
        (100, 3.05, [(2, "B", "A"), (2, "B+", "A")]),
        (65, 2.15, [(4, "D", "B+"), (3, "D+", "A")]),
        (115, 3.18, [(3, "C+", "A")]),
        (95, 2.50, [(3, "F", "B+"), (3, "D", "B")]),
        (120, 3.25, [(3, "B", "A"), (3, "B+", "A")]),
    ]

    for total_tc, old_cpa, retakes in cpa_retake_configs:
        old_points = round(total_tc * old_cpa, 2)
        delta_points = 0.0
        retake_steps = []

        for tc, old_g, new_g in retakes:
            old_val = GRADE_MAP[old_g]
            new_val = GRADE_MAP[new_g]
            diff = (new_val - old_val) * tc
            delta_points += diff
            retake_steps.append(
                f"- Môn {tc} TC: nâng từ {old_g} ({old_val}) lên {new_g} ({new_val}) -> tăng {tc} × ({new_val} - {old_val}) = {diff:.1f} điểm"
            )

        new_points = round(old_points + delta_points, 2)
        new_cpa = round(new_points / total_tc, 2)

        desc = ", ".join(f"môn {tc} TC từ {og} lên {ng}" for tc, og, ng in retakes)
        q = f"Sinh viên đã tích lũy {total_tc} tín chỉ với CPA hiện tại là {old_cpa:.2f}. Sinh viên học cải thiện {desc}. Hỏi CPA mới sau khi cập nhật điểm cải thiện là bao nhiêu?"
        ans = (
            f"Cách tính điểm tích lũy CPA mới sau khi học cải thiện điểm:\n"
            f"1. Tổng điểm tích lũy ban đầu: {total_tc} × {old_cpa:.2f} = {old_points:.1f} điểm.\n"
            f"2. Số điểm gia tăng từ các học phần cải thiện:\n"
            + "\n".join(retake_steps)
            + f"\n- Tổng điểm tăng thêm: {delta_points:.1f} điểm."
            + f"\n3. Tổng điểm tích lũy mới: {old_points:.1f} + {delta_points:.1f} = {new_points:.1f} điểm."
            + f"\n4. CPA mới = {new_points:.1f} / {total_tc} = {new_cpa:.2f}."
        )
        facts = [
            f"Tổng điểm ban đầu là {old_points:.1f}",
            f"Điểm tăng thêm do cải thiện là {delta_points:.1f}",
            f"CPA mới đạt {new_cpa:.2f}",
        ]
        nums = [f"{new_cpa:.2f}", f"{new_points:.1f}", f"{delta_points:.1f}", str(total_tc)]

        samples.append({
            "subset": "ARITHMETIC_REASONING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": CHUNKS_MATH,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    # =========================================================================
    # DẠNG 3: CẢNH BÁO HỌC VỤ & BUỘC THÔI HỌC (15 mẫu)
    # =========================================================================
    warning_configs = [
        # (Năm học, CPA, Tín chỉ nợ kỳ này, Tổng nợ đọng, Lần cảnh báo trước)
        (1, 1.15, 6, 6, 0),    # Năm 1: CPA 1.15 < 1.20 -> Canh bao 1
        (1, 1.35, 10, 10, 0),  # Năm 1: CPA 1.35 >= 1.20, nợ 10 <= 24 -> Binh thuong
        (2, 1.30, 8, 18, 0),   # Năm 2: CPA 1.30 < 1.40 -> Canh bao 1
        (2, 1.45, 12, 26, 0),  # Năm 2: nợ đọng 26 > 24 -> Canh bao 1 do no
        (2, 1.25, 9, 20, 1),   # Năm 2: CPA 1.25 < 1.40 và đã bị 1 lần trước -> Canh bao 2
        (3, 1.55, 6, 15, 0),   # Năm 3: CPA 1.55 < 1.60 -> Canh bao 1
        (3, 1.65, 4, 25, 0),   # Năm 3: nợ 25 > 24 -> Canh bao do no
        (3, 1.45, 9, 22, 2),   # Năm 3: CPA 1.45 < 1.60 và đã bị 2 lần liên tiếp -> Buoc thoi hoc
        (4, 1.75, 3, 12, 0),   # Năm 4: CPA 1.75 < 1.80 -> Canh bao 1
        (4, 1.82, 0, 10, 0),   # Năm 4: CPA 1.82 >= 1.80, nợ 10 -> Binh thuong
        (4, 1.60, 6, 28, 2),   # Năm 4: CPA 1.60 < 1.80 và nợ 28 > 24, cảnh báo 2 lần -> Buoc thoi hoc
        (1, 0.95, 12, 12, 0),  # Năm 1: CPA 0.95 < 1.20 -> Canh bao 1
        (2, 1.38, 5, 20, 1),   # Năm 2: CPA 1.38 < 1.40 -> Canh bao 2
        (3, 1.52, 7, 27, 1),   # Năm 3: CPA 1.52 < 1.60 & nợ 27 -> Canh bao 2
        (4, 1.70, 4, 16, 1),   # Năm 4: CPA 1.70 < 1.80 -> Canh bao 2
    ]

    for year, cpa, sem_debt, total_debt, prev_warn in warning_configs:
        thresholds = {1: 1.20, 2: 1.40, 3: 1.60, 4: 1.80}
        min_cpa = thresholds[year]

        is_cpa_warn = cpa < min_cpa
        is_debt_warn = total_debt > 24

        if (is_cpa_warn or is_debt_warn):
            if prev_warn >= 2:
                status = "BUOC_THOI_HOC"
                status_vn = "BUỘC THÔI HỌC (do bị cảnh báo kết quả học tập quá số lần quy định liên tiếp)"
            elif prev_warn == 1:
                status = "CANH_BAO_2"
                status_vn = "BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP LẦN 2 (Mức độ nghiêm trọng)"
            else:
                status = "CANH_BAO_1"
                status_vn = "BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP LẦN 1"
        else:
            status = "BINH_THUONG"
            status_vn = "ĐỦ ĐIỀU KIỆN TIẾP TỤC HỌC TẬP (Bình thường)"

        q = (
            f"Sinh viên năm thứ {year} tại IUH có CPA đạt {cpa:.2f}, tổng số tín chỉ nợ đọng tích lũy là {total_debt} tín chỉ, "
            f"và trước đó đã nhận {prev_warn} lần cảnh báo học vụ. Hãy xác định tình trạng học vụ chính thức của sinh viên theo quy chế?"
        )
        ans = (
            f"Đánh giá tiêu chí cảnh báo học vụ theo Quy chế đào tạo IUH:\n"
            f"1. Ngưỡng CPA tối thiểu đối với sinh viên năm thứ {year}: CPA >= {min_cpa:.2f}. "
            f"Thực tế: CPA {cpa:.2f} {'< ' + str(min_cpa) + ' (Không đạt)' if is_cpa_warn else '>= ' + str(min_cpa) + ' (Đạt)'}.\n"
            f"2. Ngưỡng tín chỉ nợ đọng tối đa cho phép: không vượt quá 24 tín chỉ. "
            f"Thực tế: {total_debt} tín chỉ {'vượt ngưỡng 24 TC (Vi phạm)' if is_debt_warn else '<= 24 TC (Hợp lệ)'}.\n"
            f"3. Lịch sử cảnh báo trước đó: {prev_warn} lần.\n"
            f"Kết luận: Sinh viên {status_vn}."
        )
        facts = [
            f"Ngưỡng CPA năm {year} là {min_cpa:.2f}",
            f"Tổng số nợ đọng là {total_debt} tín chỉ (ngưỡng 24 TC)",
            f"Tình trạng học vụ: {status}",
        ]
        nums = [f"{cpa:.2f}", f"{min_cpa:.2f}", str(total_debt), "24", status]

        samples.append({
            "subset": "ARITHMETIC_REASONING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": CHUNKS_CANHBAO,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    # =========================================================================
    # DẠNG 4: XÉT HỌC BỔNG KHUYẾN KHÍCH HỌC TẬP (10 mẫu)
    # =========================================================================
    scholarship_configs = [
        (3.85, 95, False),  # Xuat sac
        (3.70, 85, False),  # GPA Xuat sac nhung DRL 85 -> ha xuong Gioi
        (3.40, 88, False),  # Gioi
        (3.30, 75, False),  # GPA Gioi nhung DRL 75 -> ha xuong Kha
        (2.80, 78, False),  # Kha
        (3.90, 92, True),   # Rớt môn F -> Khong dat
        (3.50, 65, False),  # DRL < 70 -> Khong dat
        (2.30, 85, False),  # GPA < 2.50 -> Khong dat
        (3.62, 91, False),  # Xuat sac
        (3.25, 82, False),  # Gioi
    ]

    for gpa, drl, has_f in scholarship_configs:
        if has_f:
            tier = "KHONG_DAT"
            tier_vn = "KHÔNG ĐỦ ĐIỀU KIỆN XÉT HỌC BỔNG (do có học phần bị điểm F/học lại trong kỳ)"
        elif gpa < 2.50 or drl < 70:
            tier = "KHONG_DAT"
            tier_vn = "KHÔNG ĐỦ ĐIỀU KIỆN XÉT HỌC BỔNG (do GPA < 2.50 hoặc ĐRL < 70)"
        elif gpa >= 3.60 and drl >= 90:
            tier = "XUAT_SAC"
            tier_vn = "HỌC BỔNG KHUYẾN KHÍCH HỌC TẬP LOẠI XUẤT SẮC"
        elif gpa >= 3.20 and drl >= 80:
            tier = "GIOI"
            tier_vn = "HỌC BỔNG KHUYẾN KHÍCH HỌC TẬP LOẠI GIỎI"
        elif gpa >= 2.50 and drl >= 70:
            tier = "KHA"
            tier_vn = "HỌC BỔNG KHUYẾN KHÍCH HỌC TẬP LOẠI KHÁ"
        else:
            tier = "KHONG_DAT"
            tier_vn = "KHÔNG ĐỦ ĐIỀU KIỆN XÉT HỌC BỔNG"

        fail_str = "có 1 môn bị điểm F (phải học lại)" if has_f else "không có môn nào bị điểm F"
        q = f"Sinh viên có GPA học kỳ đạt {gpa:.2f}, điểm rèn luyện (ĐRL) đạt {drl} điểm, và trong kỳ {fail_str}. Hỏi sinh viên đạt loại học bổng khuyến khích học tập nào của IUH?"
        ans = (
            f"Quy chế xét học bổng khuyến khích học tập tại IUH:\n"
            f"1. Điều kiện tiên quyết: Không có môn học bị điểm F trong học kỳ.\n"
            f"2. Khung phân loại:\n"
            f"   - Loại Xuất sắc: GPA >= 3.60 VÀ ĐRL >= 90.\n"
            f"   - Loại Giỏi: GPA >= 3.20 VÀ ĐRL >= 80.\n"
            f"   - Loại Khá: GPA >= 2.50 VÀ ĐRL >= 70.\n"
            f"3. Đánh giá trường hợp của bạn: GPA = {gpa:.2f}, ĐRL = {drl}, {fail_str}.\n"
            f"Kết luận: Sinh viên được xếp loại: {tier_vn}."
        )
        facts = [
            f"GPA học kỳ: {gpa:.2f}, ĐRL: {drl}",
            f"Điều kiện rớt môn: {'Vi phạm' if has_f else 'Hợp lệ'}",
            f"Kết quả phân hạng học bổng: {tier}",
        ]
        nums = [f"{gpa:.2f}", str(drl), tier]

        samples.append({
            "subset": "ARITHMETIC_REASONING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": CHUNKS_MATH,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    # =========================================================================
    # DẠNG 5: TÍNH HỌC PHÍ VÀ MIỄN GIẢM HỌC PHÍ CHÍNH SÁCH (10 mẫu)
    # =========================================================================
    tuition_configs = [
        # (Số TC Lý thuyết, Số TC Thực hành, Đơn giá LT, Đơn giá TH, % Miễn giảm)
        (12, 4, 650000, 850000, 100),  # Miễn 100%
        (15, 3, 650000, 850000, 70),   # Giảm 70%
        (14, 5, 650000, 850000, 50),   # Giảm 50%
        (16, 2, 710000, 960000, 100),  # Miễn 100% CLC
        (10, 6, 650000, 850000, 70),   # Giảm 70%
        (18, 0, 650000, 850000, 50),   # Giảm 50%
        (11, 4, 650000, 850000, 100),  # Miễn 100%
        (13, 5, 710000, 960000, 70),   # Giảm 70% CLC
        (15, 4, 650000, 850000, 50),   # Giảm 50%
        (12, 6, 710000, 960000, 50),   # Giảm 50% CLC
    ]

    for tc_lt, tc_th, price_lt, price_th, discount in tuition_configs:
        raw_lt = tc_lt * price_lt
        raw_th = tc_th * price_th
        total_raw = raw_lt + raw_th
        reduced_amount = int(total_raw * (discount / 100.0))
        net_payable = total_raw - reduced_amount

        q = (
            f"Kỳ này sinh viên đăng ký {tc_lt} tín chỉ lý thuyết (đơn giá {price_lt:,} đ/TC) và {tc_th} tín chỉ thực hành "
            f"(đơn giá {price_th:,} đ/TC). Sinh viên thuộc đối tượng chính sách được miễn giảm {discount}% học phí. "
            f"Hãy tính tổng học phí gốc, số tiền được giảm và số tiền sinh viên thực tế phải nộp?"
        )
        ans = (
            f"Cách tính học phí và chế độ miễn giảm tại IUH:\n"
            f"1. Học phí lý thuyết: {tc_lt} × {price_lt:,} = {raw_lt:,} VNĐ.\n"
            f"2. Học phí thực hành: {tc_th} × {price_th:,} = {raw_th:,} VNĐ.\n"
            f"3. Tổng học phí gốc: {raw_lt:,} + {raw_th:,} = {total_raw:,} VNĐ.\n"
            f"4. Số tiền được miễn giảm ({discount}%): {total_raw:,} × {discount}% = {reduced_amount:,} VNĐ.\n"
            f"5. Số tiền học phí thực tế phải đóng: {total_raw:,} - {reduced_amount:,} = {net_payable:,} VNĐ."
        )
        facts = [
            f"Tổng học phí gốc là {total_raw:,} VNĐ",
            f"Số tiền được miễn giảm {discount}% là {reduced_amount:,} VNĐ",
            f"Số tiền thực đóng là {net_payable:,} VNĐ",
        ]
        nums = [f"{net_payable:,}", f"{reduced_amount:,}", f"{total_raw:,}", str(discount)]

        samples.append({
            "subset": "ARITHMETIC_REASONING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": CHUNKS_HOCPHI,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    return samples


if __name__ == "__main__":
    math_samples = get_engine2_arithmetic_samples()
    print(f"Generated Academic Math Samples: {len(math_samples)}")
    for i, s in enumerate(math_samples[:3]):
        print(f"Sample #{i+1}: {s['question'][:80]} -> nums: {s['expected_numeric_values']}")
