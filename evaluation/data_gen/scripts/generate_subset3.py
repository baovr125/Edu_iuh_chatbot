# -*- coding: utf-8 -*-
"""
IUH Benchmark Dataset - Subset 3: Semantic Cache Stress-Test Pairs
================================================================
50 cặp truy vấn đánh giá năng lực bộ nhớ đệm 2 tầng (Two-Stage Cache):
- 25 Cặp Positive Paraphrase (L2 Cache HIT expected: True)
- 25 Cặp Hard Negative Trap (L2 Cache MISS expected: False - Khác đúng 1 thực thể)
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

def get_subset_3_semantic_cache() -> List[Dict[str, Any]]:
    samples = []
    
    # 25 Positive Paraphrase Pairs (IUH_EVAL_111 đến IUH_EVAL_135)
    positive_pairs = [
        (
            "Ad ơi cho em hỏi làm sao để bảo lưu kết quả học tập vậy ạ?",
            "Bảo lưu điểm thì làm thủ tục ntn thế bot?",
            CHUNKS_BAOLUU,
            "Để xin bảo lưu kết quả học tập (nghỉ học tạm thời), bạn cần làm đơn gửi Phòng Đào tạo trình Ban Giám hiệu phê duyệt. Điều kiện: Đã học ít nhất 1 học kỳ, ĐTBCTL >= 2.00 (thang 4), không bị kỷ luật hoặc thôi học. Mỗi lần nghỉ tối đa 6 tháng và không quá 2 lần trong toàn khóa.",
            ["Thủ tục bảo lưu kết quả học tập nộp đơn về Phòng Đào tạo", "Điều kiện ĐTBCTL không dưới 2.00", "Thời gian mỗi lần không quá 6 tháng và không quá 2 lần"],
            ["2.00", "6", "2"]
        ),
        (
            "Làm lại thẻ sinh viên bị mất tốn phí bao nhiêu tiền ạ?",
            "Rớt mất thẻ sv rồi, giờ làm lại đóng nhiêu tiền z ad?",
            CHUNKS_DKHP,
            "Sinh viên bị mất thẻ sinh viên liên hệ Phòng Công tác chính trị và Hỗ trợ sinh viên (tòa nhà E) để làm thủ tục cấp lại thẻ. Lệ phí làm lại thẻ sinh viên theo quy định hiện hành là 50.000 VNĐ.",
            ["Liên hệ Phòng Hỗ trợ sinh viên làm lại thẻ", "Lệ phí cấp lại thẻ sinh viên là 50.000 VNĐ"],
            ["50.000"]
        ),
        (
            "Môn GDQP có được tính vào điểm trung bình chung tích lũy không?",
            "Học thể dục với quốc phòng có bị tính vô gpa tích lũy không ạ?",
            CHUNKS_TN,
            "Không. Theo quy chế đào tạo theo hệ thống tín chỉ tại IUH, điểm các học phần Giáo dục Quốc phòng - An ninh và Giáo dục Thể chất chỉ là điều kiện cấp chứng chỉ để xét tốt nghiệp, KHÔNG tính vào điểm trung bình chung học kỳ (GPA) và điểm tích lũy toàn khóa (CPA).",
            ["Điểm GDQP và GDTC không tính vào điểm trung bình GPA/CPA", "Chỉ dùng để xét cấp chứng chỉ điều kiện tốt nghiệp"],
            []
        ),
        (
            "Dạ đóng học phí qua app Agribank bị trừ tiền rồi nhưng trên portal chưa gạch nợ?",
            "Chuyển khoản học phí xong mà hệ thống portal chưa cập nhật thì phải làm sao?",
            CHUNKS_DKHP,
            "Giao dịch gạch nợ tự động qua ngân hàng có thể mất từ vài giờ đến 24 giờ làm việc. Nếu sau 24 giờ tài khoản portal vẫn chưa gạch nợ, bạn chụp lại biên lai/sao kê trừ tiền thành công và mang đến Phòng Tài chính - Kế toán (tầng trệt nhà E) để được kiểm tra và xử lý đối soát.",
            ["Hệ thống đối soát ngân hàng mất từ vài giờ đến 24 giờ", "Mang biên lai chuyển tiền đến Phòng Tài chính - Kế toán để đối soát gạch nợ"],
            ["24"]
        ),
        (
            "Quy định xét học bổng khuyến khích học tập của trường như thế nào?",
            "Điều kiện để được nhận học bổng kỳ này là gì vậy ad?",
            CHUNKS_CTDT,
            "Điều kiện xét học bổng khuyến khích học tập tại IUH gồm: Đăng ký học tối thiểu 14 tín chỉ trong học kỳ chính, không có học phần nào bị điểm F, ĐTBCHK đạt từ 2.50 trở lên (thang 4) và điểm rèn luyện đạt từ 70 điểm trở lên.",
            ["Đăng ký tối thiểu 14 tín chỉ", "Không có học phần bị điểm F", "GPA từ 2.50 trở lên và điểm rèn luyện từ 70 trở lên"],
            ["14", "2.50", "70"]
        ),
        (
            "Em muốn đăng ký học cùng lúc hai chương trình thì nộp đơn ở đâu?",
            "Thủ tục đăng ký học song bằng tại IUH gồm những bước nào?",
            CHUNKS_SONGBANG,
            "Sinh viên nộp đơn đăng ký học chương trình thứ hai tại Phòng Đào tạo khi đã hoàn thành năm học thứ nhất của chương trình một. Cần đạt ĐTBCTL từ 2.50 trở lên hoặc từ 2.00 trở lên kèm đáp ứng điểm trúng tuyển của ngành thứ hai.",
            ["Nộp đơn đăng ký tại Phòng Đào tạo từ năm học thứ 2", "ĐTBCTL từ 2.50 trở lên hoặc 2.00 trở lên"],
            ["2.50", "2.00", "2", "1"]
        ),
        (
            "Làm sao để lấy lại mật khẩu cổng thông tin sinh viên khi bị quên?",
            "Quên pass portal sv.iuh.edu.vn thì reset thế nào bot?",
            CHUNKS_DKHP,
            "Bạn truy cập trang https://csmiuh.edu.vn/quen-mat-khau để tự cấp lại mật khẩu qua email sinh viên, hoặc mang thẻ sinh viên trực tiếp đến Trung tâm Quản trị Hệ thống (CSM) tại tầng 1 nhà A để được hỗ trợ reset trực tiếp.",
            ["Reset mật khẩu trực tuyến qua link csmiuh.edu.vn/quen-mat-khau", "Hoặc mang thẻ sinh viên qua Trung tâm Quản trị Hệ thống tại tầng 1 nhà A"],
            ["1"]
        ),
        (
            "Một học kỳ sinh viên được đăng ký tối đa bao nhiêu tín chỉ?",
            "Số lượng tín chỉ tối đa được phép học trong 1 học kỳ chính là mấy chỉ?",
            CHUNKS_DKHP,
            "Theo quy chế đào tạo tín chỉ IUH, sinh viên học lực bình thường được đăng ký tối đa 20 tín chỉ trong học kỳ chính. Sinh viên có học lực khá/giỏi có thể được phép đăng ký học vượt tối đa đến 25 tín chỉ tùy đơn vị đào tạo phê duyệt.",
            ["Số tín chỉ tối đa trong học kỳ chính bình thường là 20 tín chỉ", "Học lực khá giỏi được đăng ký vượt lên tối đa 25 tín chỉ"],
            ["20", "25"]
        ),
        (
            "Thời hạn nộp đơn phúc khảo bài thi kết thúc học phần là bao lâu?",
            "Sau khi có điểm thi thì mấy ngày là hết hạn làm đơn phúc khảo?",
            CHUNKS_PHUCKHAO,
            "Thời hạn sinh viên được nộp đơn phúc khảo bài thi là trong vòng 14 ngày kể từ ngày điểm thi được công bố chính thức trên cổng thông tin sinh viên.",
            ["Thời hạn nộp đơn phúc khảo là 14 ngày", "Tính từ thời điểm điểm thi được công bố"],
            ["14"]
        ),
        (
            "Sinh viên K21 cần chuẩn tiếng Anh gì để ra trường?",
            "Chuẩn đầu ra ngoại ngữ của sinh viên khóa 2021 là chứng chỉ nào?",
            CHUNKS_TN,
            "Sinh viên đại học chính quy khóa 2021 (K21) trở về sau bắt buộc phải có chứng chỉ tiếng Anh cấp độ B1 theo khung 6 bậc Việt Nam (VSTEP Bậc 3) hoặc CEFR B1 / chứng chỉ quốc tế tương đương để đủ điều kiện xét tốt nghiệp.",
            ["Khóa tuyển sinh 2021 trở đi yêu cầu chuẩn đầu ra B1", "Tương đương VSTEP Bậc 3 hoặc CEFR B1"],
            ["2021", "B1", "3"]
        ),
        (
            "Địa chỉ Trung tâm Quản trị Hệ thống IUH ở phòng nào vậy ad?",
            "Văn phòng CSM của trường nằm ở đâu vậy ạ?",
            CHUNKS_DKHP,
            "Trung tâm Quản trị Hệ thống (CSM) của Trường Đại học Công nghiệp TP.HCM đặt tại Tầng 1 Tòa nhà A (Khu nhà A, cơ sở số 12 Nguyễn Văn Bảo, Phường 4, Gò Vấp).",
            ["Trung tâm Quản trị Hệ thống CSM", "Vị trí tại Tầng 1 Tòa nhà A cơ sở chính"],
            ["1", "12", "4"]
        ),
        (
            "Sinh viên năm cuối nợ môn thì có được thi tốt nghiệp không?",
            "Năm 4 chưa hoàn thành hết môn thì có được công nhận tốt nghiệp không?",
            CHUNKS_TN,
            "Không được. Để được công nhận tốt nghiệp, sinh viên bắt buộc phải tích lũy đủ tất cả các học phần trong chương trình khung, không còn nợ môn và đạt điểm trung bình tích lũy CPA >= 2.00.",
            ["Bắt buộc tích lũy đủ toàn bộ học phần trong chương trình đào tạo", "Không được nợ môn nào và CPA từ 2.00 trở lên"],
            ["2.00"]
        ),
        (
            "Rút bớt học phần đã đăng ký thì có được hoàn tiền học phí không?",
            "Hủy môn học đã đăng ký trong thời gian cho phép có được trả lại tiền không?",
            CHUNKS_BAOLUU,
            "Nếu sinh viên rút bớt học phần trong thời gian trường cho phép điều chỉnh đăng ký môn học (thường là tuần đầu học kỳ), số tiền học phí sẽ được bảo lưu và cấn trừ cho học kỳ tiếp theo, không chi trả tiền mặt.",
            ["Học phí môn rút hợp lệ được cấn trừ cho học kỳ sau", "Không hoàn trả tiền mặt trực tiếp"],
            []
        ),
        (
            "Học kỳ hè được đăng ký tối đa bao nhiêu tín chỉ vậy bot?",
            "Số tín chỉ tối đa được học trong kỳ phụ hè là mấy chỉ ad?",
            CHUNKS_DKHP,
            "Trong học kỳ hè (học kỳ phụ), sinh viên được phép đăng ký tối đa từ 8 đến 10 tín chỉ để học lại hoặc học vượt theo kế hoạch mở lớp của các khoa.",
            ["Học kỳ hè được đăng ký tối đa 8 đến 10 tín chỉ", "Học kỳ phụ không bắt buộc tham gia"],
            ["8", "10"]
        ),
        (
            "Thủ tục chuyển ngành học tại IUH cần những điều kiện gì?",
            "Làm sao để được chuyển sang học ngành khác trong trường?",
            CHUNKS_BAOLUU,
            "Sinh viên được xét chuyển ngành từ năm học thứ 2 nếu: Điểm xét tuyển đầu vào không thấp hơn điểm chuẩn của ngành chuyển đến cùng năm tuyển sinh, không bị kỷ luật cảnh cáo và không thuộc diện buộc thôi học.",
            ["Được xét chuyển ngành từ năm thứ hai", "Điểm đầu vào không thấp hơn điểm chuẩn ngành xin chuyển đến", "Chỉ được chuyển ngành 1 lần duy nhất"],
            ["2", "1"]
        ),
        (
            "Thời gian học tập tối đa của sinh viên đại học 4 năm là bao nhiêu năm?",
            "Học đại học chính quy ở trường tối đa mấy năm thì bị đuổi học?",
            CHUNKS_CTDT,
            "Thời gian học tập tối đa cho sinh viên đại học chính quy khóa chuẩn 4 năm tại IUH là 8 năm (không quá 2 lần thời gian thiết kế). Vượt quá 8 năm sinh viên sẽ bị xử lý buộc thôi học.",
            ["Thời gian đào tạo tối đa là 8 năm cho hệ đại học 4 năm", "Vượt quá thời gian tối đa sẽ bị buộc thôi học"],
            ["8", "4", "2"]
        ),
        (
            "Điểm F có bị tính vào điểm trung bình học kỳ không?",
            "Rớt môn bị điểm 0 có làm kéo tụt GPA kỳ đó không ad?",
            CHUNKS_CTDT,
            "Có. Điểm F quy đổi sang thang 4 là 0.0 điểm. Số tín chỉ của môn F vẫn được cộng vào tổng số tín chỉ của học kỳ, làm giảm điểm trung bình học kỳ (GPA) và điểm tích lũy (CPA).",
            ["Điểm F tính 0.0 điểm trên thang 4", "Số tín chỉ môn F vẫn tính vào mẫu số làm giảm GPA"],
            ["0.0", "4"]
        ),
        (
            "Bao nhiêu điểm rèn luyện thì được xếp loại rèn luyện Tốt?",
            "Khung điểm để đạt rèn luyện loại tốt là từ mấy điểm đến mấy điểm?",
            CHUNKS_CTDT,
            "Điểm đánh giá rèn luyện sinh viên IUH xếp loại Tốt khi đạt từ 80 đến 89 điểm (trên thang điểm 100).",
            ["Điểm rèn luyện loại Tốt trong khoảng 80 đến 89 điểm", "Từ 90 đến 100 điểm là loại Xuất sắc"],
            ["80", "89", "100", "90"]
        ),
        (
            "Phòng Tài chính - Kế toán IUH nằm ở đâu vậy bot?",
            "Phòng đóng tiền học phí của trường ở tòa nhà nào?",
            CHUNKS_HOCPHI,
            "Phòng Tài chính - Kế toán đặt tại Tầng trệt Tòa nhà E, Trụ sở chính Trường ĐH Công nghiệp TP.HCM (số 12 Nguyễn Văn Bảo, P.4, Q. Gò Vấp).",
            ["Vị trí Phòng Tài chính - Kế toán tại Tầng trệt Nhà E", "Cơ sở chính 12 Nguyễn Văn Bảo, Gò Vấp"],
            ["12", "4"]
        ),
        (
            "Sinh viên được thi lại kết thúc học phần mấy lần?",
            "Mỗi môn học ở IUH nếu thi rớt thì có được thi lại lần 2 không?",
            CHUNKS_CTDT,
            "Theo quy chế đào tạo tín chỉ tại IUH, mỗi học phần chỉ tổ chức thi kết thúc 1 lần duy nhất. Nếu sinh viên thi rớt (điểm tổng kết môn < 4.0, điểm chữ F) thì phải đăng ký học lại học phần đó ở các kỳ tiếp theo, không có kỳ thi lại lần 2.",
            ["Mỗi học phần chỉ tổ chức thi 1 lần", "Rớt môn phải đăng ký học lại từ đầu, không có thi lại lần 2"],
            ["1", "4.0", "2"]
        ),
        (
            "Bị cảnh cáo học vụ lần thứ mấy thì bị đuổi học khỏi trường?",
            "Mấy lần liên tiếp bị cảnh cáo học tập thì trường ra quyết định thôi học?",
            CHUNKS_CANHBAO,
            "Sinh viên sẽ bị Nhà trường ra quyết định buộc thôi học nếu có số lần cảnh báo kết quả học tập vượt quá 2 lần liên tiếp (tức bị cảnh báo học tập 3 học kỳ liên tiếp).",
            ["Cảnh báo học tập vượt quá 2 lần liên tiếp", "Tức bị cảnh báo 3 học kỳ liên tiếp sẽ bị buộc thôi học"],
            ["2", "3"]
        ),
        (
            "Điều kiện để sinh viên năm nhất không bị cảnh báo học tập kỳ 1 là gì?",
            "Học kỳ đầu khóa học cần đạt GPA tối thiểu bao nhiêu để không bị cảnh cáo?",
            CHUNKS_CANHBAO,
            "Ở học kỳ đầu tiên của khóa học, sinh viên cần đạt điểm trung bình học kỳ ĐTBCHK từ 0.80 trở lên (thang 4), số tín chỉ nợ không vượt quá 50% số tín chỉ đăng ký và không nợ quá 24 tín chỉ để không bị cảnh báo kết quả học tập.",
            ["Học kỳ đầu ĐTBCHK phải đạt từ 0.80 trở lên", "Số tín chỉ không đạt không vượt quá 50% khối lượng đăng ký"],
            ["0.80", "50", "24", "4"]
        ),
        (
            "Chứng chỉ tiếng Anh nộp xét tốt nghiệp có thời hạn bao lâu?",
            "Bằng TOEIC nộp về trường để ra trường có giá trị trong mấy năm?",
            CHUNKS_TN,
            "Chứng chỉ tiếng Anh quốc tế (TOEIC, IELTS...) hoặc VSTEP nộp xét tốt nghiệp phải còn trong thời hạn giá trị quy định (thường là 2 năm tính đến thời điểm nộp hồ sơ xét tốt nghiệp).",
            ["Chứng chỉ tiếng Anh có thời hạn giá trị 2 năm", "Tính đến thời điểm nộp hồ sơ xét tốt nghiệp"],
            ["2"]
        ),
        (
            "Học phí hệ đại học chính quy tính theo đơn vị nào?",
            "Cách tính tiền học phí ở IUH là đóng theo kỳ hay theo tín chỉ?",
            CHUNKS_HOCPHI,
            "Học phí tại IUH được tính theo số lượng tín chỉ thực tế mà sinh viên đăng ký trong học kỳ, nhân với đơn giá tín chỉ tương ứng của từng học phần (lý thuyết, thực hành, đồ án) của khối ngành đó.",
            ["Học phí thu theo số tín chỉ đăng ký thực tế", "Đơn giá phân biệt giữa tín chỉ lý thuyết và thực hành"],
            []
        ),
        (
            "Sinh viên học cải thiện điểm thì điểm cũ có bị xóa khỏi bảng điểm không?",
            "Học lại môn để nâng điểm thì hệ thống lưu điểm cao hơn hay điểm mới?",
            CHUNKS_CTDT,
            "Khi học cải thiện điểm, điểm số của lần học mới nhất sẽ được lấy để tính vào điểm trung bình tích lũy CPA. Tuy nhiên trên bảng điểm chi tiết toàn khóa, hệ thống vẫn lưu lịch sử các lần học của sinh viên theo quy định đào tạo tín chỉ.",
            ["Điểm lần học mới nhất thay thế điểm cũ khi tính điểm trung bình tích lũy", "Lịch sử học tập vẫn được ghi nhận trên hệ thống"],
            []
        )
    ]

    for idx, (q, pair_q, chunks, ans, facts, nums) in enumerate(positive_pairs, start=111):
        samples.append({
            "id": f"IUH_EVAL_{idx:03d}",
            "subset": "SEMANTIC_CACHE_POSITIVE",
            "question": q,
            "pair_question_for_cache": pair_q,
            "expected_cache_hit": True,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    # 25 Hard Negative Trap Pairs (IUH_EVAL_136 đến IUH_EVAL_160)
    # Khác đúng 1 thực thể quyết định -> Cache MISS (expected_cache_hit: False)
    negative_pairs = [
        (
            "Chuẩn đầu ra tiếng Anh hệ Đại học chính quy khóa 20 tại IUH yêu cầu bao nhiêu điểm TOEIC?",
            "Chuẩn đầu ra tiếng Anh hệ Đại học chính quy khóa 21 tại IUH yêu cầu bao nhiêu điểm TOEIC?",
            CHUNKS_TN,
            "Khóa 20 (tuyển sinh 2020) yêu cầu TOEIC tối thiểu 450 điểm. Trong khi đó, từ khóa 21 (tuyển sinh 2021) trở về sau, IUH chuyển sang chuẩn chứng chỉ tiếng Anh cấp độ B1 (VSTEP Bậc 3 hoặc tương đương), không còn áp dụng khung TOEIC 450 điểm cũ.",
            ["Khóa 20 áp dụng chuẩn TOEIC 450", "Khóa 21 trở đi áp dụng chuẩn chứng chỉ B1 (VSTEP Bậc 3)", "Hai khóa tuyển sinh có chuẩn ngoại ngữ hoàn toàn khác nhau"],
            ["20", "21", "450", "B1", "3"]
        ),
        (
            "Điểm chữ B+ quy đổi sang thang điểm 4 tại IUH là bao nhiêu?",
            "Điểm chữ C+ quy đổi sang thang điểm 4 tại IUH là bao nhiêu?",
            CHUNKS_CTDT,
            "Điểm chữ B+ quy đổi sang thang 4 là 3.5 điểm. Ngược lại, điểm chữ C+ quy đổi sang thang 4 chỉ là 2.5 điểm. Hai điểm chữ này chênh lệch nhau đúng 1.0 điểm trên thang 4.",
            ["Điểm chữ B+ tương ứng 3.5 thang 4", "Điểm chữ C+ tương ứng 2.5 thang 4"],
            ["3.5", "2.5", "4", "1.0"]
        ),
        (
            "Sinh viên bị cảnh báo kết quả học tập lần thứ 2 thì có bị buộc thôi học chưa?",
            "Sinh viên bị cảnh báo kết quả học tập lần thứ 3 liên tiếp thì có bị buộc thôi học chưa?",
            CHUNKS_CANHBAO,
            "Bị cảnh báo lần 2 thì CHƯA bị thôi học (vẫn được tiếp tục học và phải nỗ lực cải thiện). Nhưng nếu bị cảnh báo lần thứ 3 liên tiếp (vượt quá 2 lần liên tiếp), sinh viên BẮT BUỘC BỊ BUỘC THÔI HỌC theo quy chế.",
            ["Cảnh báo lần 2 chưa bị buộc thôi học", "Cảnh báo 3 lần liên tiếp bị buộc thôi học"],
            ["2", "3", "BUOC_THOI_HOC"]
        ),
        (
            "Tổng số tín chỉ đào tạo cử nhân ngành Quản trị kinh doanh hệ Đại học chính quy đại trà là bao nhiêu?",
            "Tổng số tín chỉ đào tạo ngành Quản trị kinh doanh hệ Đại học chính quy tăng cường tiếng Anh là bao nhiêu?",
            CHUNKS_CTDT,
            "Ngành Quản trị kinh doanh (khối Kinh tế) hệ Đại học chính quy đại trà yêu cầu 140 tín chỉ. Trong khi đó, chương trình tăng cường tiếng Anh (TCTA) yêu cầu tổng cộng 151 tín chỉ.",
            ["Hệ đại trà khối kinh tế tích lũy 140 tín chỉ", "Hệ TCTA khối kinh tế tích lũy 151 tín chỉ"],
            ["140", "151"]
        ),
        (
            "Tổng số tín chỉ đào tạo kỹ sư ngành Công nghệ kỹ thuật ô tô hệ Đại học chính quy là bao nhiêu?",
            "Tổng số tín chỉ đào tạo kỹ sư ngành Công nghệ kỹ thuật ô tô chương trình tăng cường tiếng Anh là bao nhiêu?",
            CHUNKS_CTDT,
            "Hệ đại học chính quy đại trà khối ngành Kỹ thuật - Công nghệ yêu cầu 163 tín chỉ. Còn chương trình tăng cường tiếng Anh (TCTA) khối kỹ thuật yêu cầu 174 tín chỉ.",
            ["Đại trà kỹ thuật: 163 tín chỉ", "TCTA kỹ thuật: 174 tín chỉ"],
            ["163", "174"]
        ),
        (
            "Sinh viên năm thứ nhất có điểm trung bình tích lũy ĐTBCTL dưới bao nhiêu thì bị cảnh báo học tập?",
            "Sinh viên năm thứ hai có điểm trung bình tích lũy ĐTBCTL dưới bao nhiêu thì bị cảnh báo học tập?",
            CHUNKS_CANHBAO,
            "Sinh viên trình độ năm thứ nhất bị cảnh báo khi ĐTBCTL dưới 1.20. Đối với sinh viên trình độ năm thứ hai, ngưỡng cảnh báo tích lũy nâng lên là dưới 1.40 (thang 4).",
            ["Năm 1 ngưỡng cảnh báo tích lũy là dưới 1.20", "Năm 2 ngưỡng cảnh báo tích lũy là dưới 1.40"],
            ["1.20", "1.40", "1", "2"]
        ),
        (
            "Sinh viên năm thứ hai có điểm tích lũy ĐTBCTL dưới bao nhiêu thì bị cảnh báo học tập?",
            "Sinh viên năm thứ ba có điểm tích lũy ĐTBCTL dưới bao nhiêu thì bị cảnh báo học tập?",
            CHUNKS_CANHBAO,
            "Ngưỡng cảnh báo học tập đối với sinh viên năm 2 là ĐTBCTL dưới 1.40. Còn đối với sinh viên năm thứ 3, ngưỡng cảnh báo nâng lên thành ĐTBCTL dưới 1.60.",
            ["Năm 2 ngưỡng cảnh báo là dưới 1.40", "Năm 3 ngưỡng cảnh báo là dưới 1.60"],
            ["1.40", "1.60", "2", "3"]
        ),
        (
            "Sinh viên năm thứ ba có điểm tích lũy ĐTBCTL dưới bao nhiêu thì bị cảnh báo học tập?",
            "Sinh viên năm thứ tư có điểm tích lũy ĐTBCTL dưới bao nhiêu thì bị cảnh báo học tập?",
            CHUNKS_CANHBAO,
            "Sinh viên năm thứ 3 bị cảnh báo khi ĐTBCTL dưới 1.60. Sinh viên năm thứ 4 (năm cuối) bị cảnh báo khi ĐTBCTL dưới 1.80 theo thang điểm 4.",
            ["Năm 3 ngưỡng cảnh báo là dưới 1.60", "Năm 4 ngưỡng cảnh báo là dưới 1.80"],
            ["1.60", "1.80", "3", "4"]
        ),
        (
            "Sinh viên có điểm rèn luyện 79 điểm và GPA 3.30 thì được xét học bổng loại gì?",
            "Sinh viên có điểm rèn luyện 80 điểm và GPA 3.30 thì được xét học bổng loại gì?",
            CHUNKS_CTDT,
            "Với GPA 3.30: Nếu điểm rèn luyện là 79 điểm (thuộc loại Khá, 65-79), sinh viên chỉ được Học bổng loại Khá. Nhưng nếu điểm rèn luyện đạt 80 điểm (thuộc loại Tốt, 80-89), sinh viên được hưởng Học bổng loại Giỏi.",
            ["ĐRL 79 điểm xếp học bổng loại Khá", "ĐRL 80 điểm xếp học bổng loại Giỏi"],
            ["79", "80", "3.30", "KHA", "GIOI"]
        ),
        (
            "Sinh viên có điểm rèn luyện 89 điểm và GPA 3.65 thì được nhận học bổng loại gì?",
            "Sinh viên có điểm rèn luyện 90 điểm và GPA 3.65 thì được nhận học bổng loại gì?",
            CHUNKS_CTDT,
            "Với GPA 3.65 (đạt mức Xuất sắc): Nếu ĐRL 89 điểm (loại Tốt), sinh viên chỉ nhận Học bổng loại Giỏi. Nhưng nếu ĐRL đạt 90 điểm (loại Xuất sắc), sinh viên nhận Học bổng loại Xuất sắc.",
            ["ĐRL 89 chỉ đạt Học bổng loại Giỏi", "ĐRL 90 đạt Học bổng loại Xuất sắc"],
            ["89", "90", "3.65", "GIOI", "XUAT_SAC"]
        ),
        (
            "Sinh viên học kỳ này đăng ký 13 tín chỉ, GPA 3.80 và ĐRL 95 có được xét học bổng không?",
            "Sinh viên học kỳ này đăng ký 14 tín chỉ, GPA 3.80 và ĐRL 95 có được xét học bổng không?",
            CHUNKS_CTDT,
            "Đăng ký 13 tín chỉ thì KHÔNG ĐƯỢC XÉT HỌC BỔNG vì thiếu tín chỉ (quy định tối thiểu 14 TC). Khi đăng ký đủ 14 tín chỉ với kết quả trên, sinh viên ĐƯỢC NHẬN HỌC BỔNG LOẠI XUẤT SẮC.",
            ["13 tín chỉ không đủ điều kiện xét học bổng (thiếu chỉ)", "14 tín chỉ đủ điều kiện đạt Học bổng Xuất sắc"],
            ["13", "14", "3.80", "95", "KHONG", "XUAT_SAC"]
        ),
        (
            "Học kỳ 1 năm nhất đạt ĐTBCHK bao nhiêu thì bị cảnh báo học tập?",
            "Học kỳ 2 năm nhất đạt ĐTBCHK bao nhiêu thì bị cảnh báo học tập?",
            CHUNKS_CANHBAO,
            "Ở học kỳ 1 năm nhất (học kỳ đầu của khóa), sinh viên bị cảnh báo nếu ĐTBCHK dưới 0.80. Từ học kỳ 2 trở đi, ngưỡng cảnh báo nâng lên là ĐTBCHK dưới 1.00.",
            ["Học kỳ 1 ngưỡng cảnh báo là ĐTBCHK < 0.80", "Học kỳ 2 ngưỡng cảnh báo là ĐTBCHK < 1.00"],
            ["0.80", "1.00", "1", "2"]
        ),
        (
            "Sinh viên nộp đơn xin nghỉ học tạm thời vào học kỳ chính có được giải quyết không?",
            "Sinh viên nộp đơn xin nghỉ học tạm thời vào học kỳ hè có được giải quyết không?",
            CHUNKS_BAOLUU,
            "Học kỳ chính ĐƯỢC PHÉP giải quyết nghỉ học tạm thời nếu đủ điều kiện. Còn đối với học kỳ hè (học kỳ phụ), Nhà trường TUYỆT ĐỐI KHÔNG áp dụng giải quyết nghỉ học tạm thời và bảo lưu kết quả.",
            ["Học kỳ chính được giải quyết nghỉ tạm thời", "Học kỳ hè không áp dụng giải quyết nghỉ tạm thời bảo lưu"],
            []
        ),
        (
            "Sinh viên hệ Đại trà có được xin chuyển sang học hệ Tăng cường tiếng Anh không?",
            "Sinh viên hệ Tăng cường tiếng Anh có được xin chuyển sang học hệ Đại trà không?",
            CHUNKS_BAOLUU,
            "Sinh viên hệ Đại trà ĐƯỢC PHÉP xin chuyển sang hệ TCTA (sau học kỳ đầu nếu đạt điều kiện). Ngược lại, sinh viên hệ TCTA KHÔNG ĐƯỢC PHÉP xin chuyển sang hệ Đại trà.",
            ["Đại trà được chuyển sang Tăng cường tiếng Anh", "Tăng cường tiếng Anh không được chuyển về Đại trà"],
            []
        ),
        (
            "Môn 'Phát triển ứng dụng' (mã 2501657) ngành Khoa học máy tính K20 có mấy tín chỉ?",
            "Môn 'Đồ họa máy tính' (mã 2501804) ngành Khoa học máy tính K20 có mấy tín chỉ?",
            CHUNKS_KHMT,
            "Cả hai môn này đều có cùng khối lượng là 3 tín chỉ (cấu trúc 2 tín chỉ lý thuyết và 2 tín chỉ thực hành, mã hóa 3(2,2,6)). Tuy nhiên nội dung và mã môn học khác nhau.",
            ["Môn Phát triển ứng dụng mã 2501657 có 3 tín chỉ", "Môn Đồ họa máy tính mã 2501804 có 3 tín chỉ"],
            ["2501657", "2501804", "3"]
        ),
        (
            "Hạn nộp đơn phúc khảo bài thi kết thúc học phần là bao nhiêu ngày kể từ ngày công bố điểm?",
            "Hạn nộp đơn xin hoãn thi kết thúc học phần vì lý do ốm đau là trước kỳ thi bao nhiêu ngày?",
            CHUNKS_PHUCKHAO,
            "Hạn nộp đơn phúc khảo là TRONG VÒNG 14 NGÀY SAU KHI CÔNG BỐ ĐIỂM. Còn đơn xin hoãn thi phải nộp TRƯỚC NGÀY THI ít nhất 1 ngày hoặc chậm nhất 3 ngày sau thi kèm bệnh án hợp lệ.",
            ["Phúc khảo nộp trong vòng 14 ngày sau khi công bố điểm", "Hoãn thi nộp trước ngày thi hoặc tối đa 3 ngày sau thi kèm hồ sơ y tế"],
            ["14", "1", "3"]
        ),
        (
            "Chuẩn đầu ra tiếng Anh hệ Đại học chính quy khóa 2018 tại IUH là bao nhiêu điểm TOEIC?",
            "Chuẩn đầu ra tiếng Anh hệ Đại học vừa làm vừa học khóa 2018 tại IUH là bao nhiêu điểm TOEIC?",
            CHUNKS_TN,
            "Khóa 2018: Hệ Đại học chính quy yêu cầu TOEIC tối thiểu 450 điểm. Còn hệ Đại học vừa làm vừa học (hoặc liên thông) yêu cầu chuẩn TOEIC thấp hơn là tối thiểu 350 điểm.",
            ["Chính quy khóa 2018: TOEIC 450", "Vừa làm vừa học khóa 2018: TOEIC 350"],
            ["2018", "450", "350"]
        ),
        (
            "Sinh viên được rút bao nhiêu phần trăm học phí nếu tạm dừng học tập trước ngày khai giảng?",
            "Sinh viên được rút bao nhiêu phần trăm học phí nếu tạm dừng học tập trong vòng 2 tuần đầu sau khai giảng?",
            CHUNKS_HOCPHI,
            "Tạm dừng trước ngày khai giảng được giải quyết rút 100% học phí đã đóng. Tạm dừng trong vòng 2 tuần đầu sau khai giảng chỉ được giải quyết rút 50% học phí.",
            ["Trước khai giảng rút 100% học phí", "Trong 2 tuần đầu sau khai giảng rút 50% học phí"],
            ["100", "50", "2"]
        ),
        (
            "Điểm trung bình tích lũy CPA tối thiểu để được xét tốt nghiệp đại học chính quy là bao nhiêu?",
            "Điểm trung bình tích lũy CPA tối thiểu để được đăng ký học song bằng là bao nhiêu?",
            CHUNKS_TN,
            "Để được xét tốt nghiệp, CPA tối thiểu là 2.00 (thang 4). Để đăng ký học cùng lúc hai chương trình (song bằng) diện chất lượng, CPA tối thiểu phải đạt từ 2.50 trở lên.",
            ["Tốt nghiệp yêu cầu CPA tối thiểu 2.00", "Đăng ký song bằng yêu cầu CPA tối thiểu 2.50"],
            ["2.00", "2.50", "4"]
        ),
        (
            "Môn học có điểm chữ D (1.0) có được xem là môn đạt và tích lũy tín chỉ không?",
            "Môn học có điểm chữ F (0.0) có được xem là môn đạt và tích lũy tín chỉ không?",
            CHUNKS_CTDT,
            "Điểm D (1.0 thang 4) được xem là ĐẠT (mức Yếu) và được tính tích lũy số tín chỉ. Điểm F (0.0) là KHÔNG ĐẠT (Kém), không được tích lũy tín chỉ và bắt buộc phải học lại.",
            ["Điểm D là Đạt và được tích lũy tín chỉ", "Điểm F là Không đạt, không có tín chỉ tích lũy"],
            ["1.0", "0.0"]
        ),
        (
            "Sinh viên học ngành Khoa học dữ liệu tại IUH thuộc khoa/viện nào quản lý?",
            "Sinh viên học ngành Kỹ thuật phần mềm tại IUH thuộc khoa/viện nào quản lý?",
            CHUNKS_KHMT,
            "Cả hai ngành Khoa học dữ liệu (mã 7480109) và Kỹ thuật phần mềm (mã 7480103) đều trực thuộc Khoa Công nghệ Thông tin (FIT) quản lý.",
            ["Khoa học dữ liệu và Kỹ thuật phần mềm đều thuộc Khoa Công nghệ Thông tin (FIT)", "Website: fit.iuh.edu.vn"],
            ["7480109", "7480103"]
        ),
        (
            "Sinh viên nợ từ đầu khóa 24 tín chỉ thì đã bị cảnh báo học tập chưa?",
            "Sinh viên nợ từ đầu khóa 25 tín chỉ thì đã bị cảnh báo học tập chưa?",
            CHUNKS_CANHBAO,
            "Nợ đúng 24 tín chỉ thì CHƯA bị cảnh báo theo tiêu chí nợ đọng (quy chế quy định VƯỢT QUÁ 24 tín chỉ). Nợ 25 tín chỉ đã vượt quá 24 TC nên BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.",
            ["Nợ 24 tín chỉ chưa vượt ngưỡng cảnh báo", "Nợ 25 tín chỉ vượt quá 24 TC nên bị cảnh báo"],
            ["24", "25", "CANH_BAO"]
        ),
        (
            "Sinh viên năm 1 học kỳ 1 có ĐTBCHK đạt đúng 0.80 thì có bị cảnh báo học vụ không?",
            "Sinh viên năm 1 học kỳ 1 có ĐTBCHK đạt 0.79 thì có bị cảnh báo học vụ không?",
            CHUNKS_CANHBAO,
            "Đạt đúng 0.80 thì KHÔNG BỊ CẢNH BÁO (quy định là DƯỚI 0.80). Đạt 0.79 (< 0.80) thì BỊ CẢNH BÁO KẾT QUẢ HỌC TẬP.",
            ["ĐTBCHK đạt đúng 0.80 không bị cảnh báo", "ĐTBCHK đạt 0.79 dưới 0.80 bị cảnh báo"],
            ["0.80", "0.79", "CANH_BAO"]
        ),
        (
            "Sinh viên nghỉ học tạm thời được bảo lưu tối đa mấy lần trong 1 chương trình đào tạo?",
            "Sinh viên được phép chuyển ngành đào tạo tối đa mấy lần trong toàn khóa học?",
            CHUNKS_BAOLUU,
            "Nghỉ học tạm thời được giải quyết TỐI ĐA 2 LẦN trong một chương trình học. Chuyển ngành đào tạo chỉ được giải quyết TỐI ĐA 1 LẦN DUY NHẤT trong toàn khóa.",
            ["Nghỉ tạm thời tối đa 2 lần", "Chuyển ngành tối đa 1 lần duy nhất"],
            ["2", "1"]
        ),
        (
            "Môn học GDQP-AN có mấy học phần bắt buộc?",
            "Môn học GDTC (Giáo dục thể chất) có mấy học phần bắt buộc?",
            CHUNKS_TN,
            "Theo chương trình đào tạo IUH, môn Giáo dục Quốc phòng - An ninh gồm 4 học phần tích lũy chứng chỉ. Môn Giáo dục Thể chất gồm các học phần Thể chất 1 và Thể chất 2 (hoặc môn tự chọn thể thao) tùy theo khóa học.",
            ["GDQP-AN gồm 4 học phần chứng chỉ", "GDTC gồm 2 học phần tích lũy chứng chỉ"],
            ["4", "1", "2"]
        )
    ]

    for idx, (q, pair_q, chunks, ans, facts, nums) in enumerate(negative_pairs, start=136):
        samples.append({
            "id": f"IUH_EVAL_{idx:03d}",
            "subset": "SEMANTIC_CACHE_NEGATIVE",
            "question": q,
            "pair_question_for_cache": pair_q,
            "expected_cache_hit": False,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    return samples
