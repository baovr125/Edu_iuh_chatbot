# -*- coding: utf-8 -*-
"""
IUH Benchmark Dataset - Bonus Expansion Samples (10 samples: IUH_EVAL_251 - IUH_EVAL_260)
========================================================================================
Bổ sung 10 mẫu phức hợp kết hợp quy chế và số học nâng cao.
"""

from typing import List, Dict, Any
from evaluation.data_gen.scripts.subsets_data import (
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

def get_bonus_samples() -> List[Dict[str, Any]]:
    samples = []
    
    bonus_specs = [
        # 251: Policy - Chuyển sinh hoạt Đảng
        (
            "IUH_EVAL_251",
            "POLICY_FACTOID",
            "Sinh viên là đảng viên chuyển sinh hoạt Đảng về trường IUH thì liên hệ đơn vị nào?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_DKHP,
            "Sinh viên là Đảng viên khi nhập học phải làm thủ tục chuyển sinh hoạt Đảng về Đảng bộ Trường Đại học Công nghiệp TP.HCM, liên hệ Văn phòng Đảng ủy trường (tại Nhà A) để được hướng dẫn nộp hồ sơ chuyển sinh hoạt Đảng chính thức.",
            ["Sinh viên là Đảng viên làm thủ tục chuyển sinh hoạt Đảng", "Liên hệ Văn phòng Đảng ủy tại Nhà A"],
            []
        ),
        # 252: Policy - Phân hiệu Quảng Ngãi
        (
            "IUH_EVAL_252",
            "POLICY_FACTOID",
            "Địa chỉ Phân hiệu của Trường Đại học Công nghiệp TP.HCM tại miền Trung nằm ở tỉnh nào?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_CTDT,
            "Phân hiệu của Trường Đại học Công nghiệp TP.HCM đặt tại Tỉnh Quảng Ngãi (địa chỉ: Số 938 đường Quang Trung, TP. Quảng Ngãi, Tỉnh Quảng Ngãi).",
            ["Phân hiệu miền Trung đặt tại Tỉnh Quảng Ngãi", "Số 938 đường Quang Trung, TP. Quảng Ngãi"],
            ["938"]
        ),
        # 253: Policy - Điều kiện tiếng Anh đầu vào ngành Ngôn ngữ Anh
        (
            "IUH_EVAL_253",
            "POLICY_FACTOID",
            "Sinh viên trúng tuyển ngành Ngôn ngữ Anh tại IUH có phải tham gia kỳ thi sát hạch tiếng Anh đầu vào không?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_TA,
            "Không. Quy định chuẩn tiếng Anh đầu vào của IUH nêu rõ: Ngoại trừ sinh viên ngành Ngôn ngữ Anh, tất cả sinh viên các ngành khác thuộc bậc đại học phải tham gia kỳ thi sát hạch tiếng Anh để xếp lớp phù hợp.",
            ["Ngoại trừ sinh viên ngành Ngôn ngữ Anh", "Sinh viên ngành khác bắt buộc tham gia thi sát hạch"],
            []
        ),
        # 254: Policy - Hủy học phần tự chọn
        (
            "IUH_EVAL_254",
            "POLICY_FACTOID",
            "Sau khi nhà trường mở cổng đăng ký học phần, sinh viên có được phép hủy môn tự chọn đã đăng ký không?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_DKHP,
            "Có. Trong thời gian nhà trường mở cổng cho phép đăng ký và điều chỉnh học phần (thường trong tuần đầu học kỳ), sinh viên được phép hủy học phần tự chọn đã đăng ký trực tuyến trên hệ thống dkhp.iuh.edu.vn.",
            ["Được phép hủy học phần tự chọn trong thời gian điều chỉnh", "Thực hiện trực tuyến trên website dkhp.iuh.edu.vn"],
            []
        ),
        # 255: Policy - Tách ngành tập thể
        (
            "IUH_EVAL_255",
            "POLICY_FACTOID",
            "Thời điểm phân chuyên ngành hoặc tách ngành tập thể trong đợt tuyển sinh chung do ai đề xuất?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_BAOLUU,
            "Đối với trường hợp tách ngành, chuyển chuyên ngành tập thể trong đợt tuyển sinh chung, thời điểm tách chuyên ngành do Đơn vị đào tạo (Khoa/Viện) đề xuất gửi Phòng Đào tạo trình Ban Giám hiệu xem xét và phê duyệt.",
            ["Tách ngành/chuyên ngành do Đơn vị đào tạo đề xuất", "Phòng Đào tạo trình Ban Giám hiệu phê duyệt"],
            []
        ),
        # 256: Arithmetic - GPA 7 môn học
        (
            "IUH_EVAL_256",
            "ARITHMETIC_REASONING",
            "Kỳ này em học 7 môn: Môn 1 (3 TC, A), Môn 2 (3 TC, A), Môn 3 (2 TC, B+), Môn 4 (2 TC, B), Môn 5 (3 TC, B+), Môn 6 (2 TC, C+), Môn 7 (3 TC, A). Tính GPA?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_CTDT,
            "Cách tính điểm GPA:\n- Môn 1 (3 TC, A = 4.0): 12.0.\n- Môn 2 (3 TC, A = 4.0): 12.0.\n- Môn 3 (2 TC, B+ = 3.5): 7.0.\n- Môn 4 (2 TC, B = 3.0): 6.0.\n- Môn 5 (3 TC, B+ = 3.5): 10.5.\n- Môn 6 (2 TC, C+ = 2.5): 5.0.\n- Môn 7 (3 TC, A = 4.0): 12.0.\n- Tổng tín chỉ: 3 + 3 + 2 + 2 + 3 + 2 + 3 = 18 tín chỉ.\n- Tổng điểm: 12.0 + 12.0 + 7.0 + 6.0 + 10.5 + 5.0 + 12.0 = 64.5 điểm.\n- GPA học kỳ = 64.5 / 18 = 3.58.",
            ["Tổng số tín chỉ: 18", "Tổng điểm quy đổi: 64.5", "GPA học kỳ đạt 3.58"],
            ["3.58", "64.5", "18"]
        ),
        # 257: Arithmetic - Học bổng + Miễn giảm học phí
        (
            "IUH_EVAL_257",
            "ARITHMETIC_REASONING",
            "Sinh viên được hưởng học bổng loại Giỏi trị giá 100% học phí kỳ đó (tương đương 9.500.000 VNĐ) và đồng thời thuộc diện miễn giảm 50% học phí nhà nước. Số tiền học phí thực tế sinh viên được thụ hưởng là bao nhiêu?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_HOCPHI,
            "Theo quy chế tài chính sinh viên tại IUH:\n- Chế độ miễn giảm học phí chính sách được Nhà nước hỗ trợ 50% mức trần học phí = 4.750.000 VNĐ.\n- Học bổng khuyến khích học tập là phần thưởng học tập độc lập do quỹ trường cấp (100% học phí = 9.500.000 VNĐ).\n- Sinh viên được nhận đầy đủ cả 2 chế độ: được Nhà trường chi trả toàn bộ học bổng 9.500.000 VNĐ vào tài khoản ngân hàng và được khấu trừ chính sách 50% học phí.",
            ["Học bổng khuyến khích và miễn giảm chính sách là 2 chế độ độc lập", "Sinh viên được thụ hưởng toàn bộ học bổng 9.500.000 VNĐ và miễn giảm 50%"],
            ["9.500.000", "50", "4.750.000"]
        ),
        # 258: Arithmetic - Cảnh báo nợ đọng
        (
            "IUH_EVAL_258",
            "ARITHMETIC_REASONING",
            "Sinh viên đầu năm 3 có tổng nợ đọng là 22 tín chỉ. Học kỳ 1 năm 3 sinh viên đăng ký 14 tín chỉ nhưng rớt thêm 3 tín chỉ nữa (nợ mới 3 TC). Tổng nợ đọng hiện tại là bao nhiêu và sinh viên có bị cảnh báo học tập theo tiêu chí nợ đọng không?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_CANHBAO,
            "Cách tính tổng số tín chỉ nợ đọng và đánh giá cảnh báo:\n1. Tổng tín chỉ nợ đọng mới = 22 + 3 = 25 tín chỉ.\n2. Tiêu chí cảnh báo học vụ của IUH: Tổng số tín chỉ nợ đọng từ đầu khóa học vượt quá 24 tín chỉ.\n3. Do 25 tín chỉ > 24 tín chỉ, sinh viên CHÍNH THỨC BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.",
            ["Tổng số tín chỉ nợ đọng mới là 25 tín chỉ", "Vượt quá ngưỡng quy định 24 tín chỉ", "Kết luận: Bị cảnh báo kết quả học tập"],
            ["25", "22", "3", "24", "CANH_BAO"]
        ),
        # 259: Arithmetic - Tính CPA cải thiện 3 môn
        (
            "IUH_EVAL_259",
            "ARITHMETIC_REASONING",
            "Sinh viên tích lũy 60 tín chỉ có CPA 2.50 (tổng điểm 150.0). Kỳ này học cải thiện 3 môn (mỗi môn 3 TC): Môn 1 từ D (1.0) lên B (3.0), Môn 2 từ D+ (1.5) lên A (4.0), Môn 3 từ C (2.0) lên B+ (3.5). Tính CPA mới sau cải thiện?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_CTDT,
            "Cách tính CPA mới sau khi học cải thiện 3 môn (tổng tín chỉ tích lũy vẫn là 60 TC):\n1. Điểm tăng Môn 1: 3 TC × (3.0 - 1.0) = 6.0 điểm.\n2. Điểm tăng Môn 2: 3 TC × (4.0 - 1.5) = 3 × 2.5 = 7.5 điểm.\n3. Điểm tăng Môn 3: 3 TC × (3.5 - 2.0) = 3 × 1.5 = 4.5 điểm.\n4. Tổng số điểm tích lũy tăng thêm = 6.0 + 7.5 + 4.5 = 18.0 điểm.\n5. Tổng điểm tích lũy mới = 150.0 + 18.0 = 168.0 điểm.\n6. CPA mới = 168.0 / 60 = 2.80.",
            ["Tổng điểm tăng thêm do cải thiện là 18.0 điểm", "Tổng điểm tích lũy mới đạt 168.0 điểm", "CPA mới sau cải thiện đạt 2.80"],
            ["2.80", "168.0", "150.0", "18.0", "60", "6.0", "7.5", "4.5"]
        ),
        # 260: Arithmetic - Dự toán học phí 4 năm
        (
            "IUH_EVAL_260",
            "ARITHMETIC_REASONING",
            "Chương trình cử nhân Kinh tế gồm 140 tín chỉ (120 tín chỉ lý thuyết giá 650.000đ/TC và 20 tín chỉ thực hành giá 850.000đ/TC). Tổng học phí định mức toàn khóa học là bao nhiêu tiền?",
            "RETRIEVE_AND_GENERATE",
            CHUNKS_HOCPHI,
            "Cách tính tổng học phí định mức toàn khóa:\n- Học phí 120 TC lý thuyết: 120 × 650.000 đ = 78.000.000 VNĐ.\n- Học phí 20 TC thực hành: 20 × 850.000 đ = 17.000.000 VNĐ.\n- Tổng học phí toàn khóa = 78.000.000 + 17.000.000 = 95.000.000 VNĐ.",
            ["Học phí lý thuyết: 78.000.000 VNĐ", "Học phí thực hành: 17.000.000 VNĐ", "Tổng học phí định mức toàn khóa: 95.000.000 VNĐ"],
            ["95.000.000", "78.000.000", "17.000.000", "140", "120", "20"]
        )
    ]

    for item in bonus_specs:
        s_id, subset, q, route, chunks, ans, facts, nums = item
        samples.append({
            "id": s_id,
            "subset": subset,
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": route,
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    return samples
