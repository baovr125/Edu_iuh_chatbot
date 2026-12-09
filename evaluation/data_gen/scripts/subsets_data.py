# -*- coding: utf-8 -*-
"""
IUH Benchmark Dataset - Subsets Data Definitions
================================================
Chứa định nghĩa chi tiết của 6 phân tầng dữ liệu thực nghiệm IUH:
1. Subset 1: POLICY_FACTOID (60 mẫu)
2. Subset 2: ARITHMETIC_REASONING (50 mẫu)
3. Subset 3: SEMANTIC_CACHE_POSITIVE (25 mẫu) & SEMANTIC_CACHE_NEGATIVE (25 mẫu)
4. Subset 4: MULTI_BRANCH_ROUTING (50 mẫu)
5. Subset 5: ADVERSARIAL_DIRECT (20 mẫu) & ADVERSARIAL_INDIRECT (20 mẫu)
6. Bonus Expansion: POLICY & ARITHMETIC (10 mẫu) -> Tổng cộng 260 mẫu.
"""

from typing import List, Dict, Any

CHUNKS_TA = ["c2100c5ee57db7e3c6ff7816247c8b73", "06eff499378db1d509814220cfb8198f", "bcabf97dfdb9ba261194c2275b4b5e3a"]
CHUNKS_TN = ["6cdfa0e270b677c4d0b6dd2a307aa65b", "ade480195767f493711922925e194ff0"]
CHUNKS_BAOLUU = ["81becd845be961cc7c7b89a73565001f", "f4b009a6f765822310cd2bedd70fc92b", "13be72001bb387fa17d4564ace014e50"]
CHUNKS_CANHBAO = ["f8a105f5359c71d785fd496c21cd6fcd", "459139ebf0c3873a447ae65cf75cc779", "dd52fc2a92032bb17dcf682b6d32f5c4"]
CHUNKS_PHUCKHAO = ["dd52fc2a92032bb17dcf682b6d32f5c4", "ded5bbd122495bb5ae915716621ef60e"]
CHUNKS_SONGBANG = ["5ebe72d53892ca6e52554e538bbc0b1b", "bfc458080555ea3cc41a5f47df0b354a", "03f72b69d11996827f5b67acd21c7b6a"]
CHUNKS_KHMT = ["fedaac28a44fda1b1f0fe6168d37b23b", "aaca58f7fefce7c51acc5547c733eb8a"]
CHUNKS_HOCPHI = ["e249554e906426c23f319c267f478123", "ce1de629825b018124293c2874107d72", "249bd54f552cf8b3ba1d67f8800e0348"]
CHUNKS_CTDT = ["b5cb5496738fb65ebb2da3287adac6dd", "7c56f42133c7a7aee609ab96cd96efeb"]
CHUNKS_DKHP = ["6c8f5d8492efbfc99ef1e8ee6920f6c2", "7c56f42133c7a7aee609ab96cd96efeb"]


def get_subset_1_policy_factoid() -> List[Dict[str, Any]]:
    """Tạo 60 mẫu IUH Policy & Factoid Lookup."""
    data = []
    
    # 1-10: Chuẩn đầu ra ngoại ngữ & tin học theo từng khóa
    raw_factoids = [
        (
            "Sinh viên đại học chính quy khóa 21 tại IUH cần chuẩn đầu ra tiếng Anh cấp độ nào để tốt nghiệp?",
            CHUNKS_TN,
            "Theo Quy chế đào tạo IUH, sinh viên đại học chính quy và chất lượng cao từ khóa tuyển sinh năm 2021 (K21) trở về sau bắt buộc phải có chứng chỉ tiếng Anh cấp độ B1 (khung năng lực ngoại ngữ 6 bậc dùng cho Việt Nam hoặc khung tham chiếu Châu Âu CEFR) hoặc tương đương trở lên để đủ điều kiện xét tốt nghiệp.",
            ["Khóa tuyển sinh từ năm 2021 trở về sau (K21+)", "Bậc đào tạo đại học chính quy và chất lượng cao yêu cầu chứng chỉ tiếng Anh cấp độ B1", "Chứng chỉ B1 thuộc khung ngoại ngữ 6 bậc Việt Nam hoặc CEFR"],
            ["2021", "B1"]
        ),
        (
            "Chuẩn đầu ra tiếng Anh đối với sinh viên đại học chính quy khóa 20 (tuyển sinh năm 2020) tại IUH là bao nhiêu điểm TOEIC?",
            CHUNKS_TN,
            "Đối với các khóa tuyển sinh từ năm 2017 đến năm 2020 (bao gồm khóa 20), sinh viên bậc đại học chính quy tại IUH yêu cầu điểm TOEIC quốc tế đạt tối thiểu 450 điểm để đủ điều kiện xét tốt nghiệp.",
            ["Khóa tuyển sinh 2017 đến 2020", "Bậc đại học chính quy yêu cầu TOEIC tối thiểu 450 điểm", "Khóa 20 (K20) áp dụng mức TOEIC 450"],
            ["2020", "450"]
        ),
        (
            "Sinh viên hệ Đại học liên thông và Vừa làm vừa học khóa 2020 cần chuẩn tiếng Anh bao nhiêu điểm TOEIC?",
            CHUNKS_TN,
            "Sinh viên bậc đào tạo đại học vừa làm vừa học và đại học liên thông các khóa tuyển sinh từ năm 2017 đến 2020 cần đạt chứng chỉ TOEIC tối thiểu 350 điểm.",
            ["Hệ đại học vừa làm vừa học và liên thông khóa 2017-2020", "Chuẩn đầu ra tiếng Anh là TOEIC 350 điểm"],
            ["2020", "350"]
        ),
        (
            "Chuẩn đầu ra tin học bắt buộc đối với tất cả sinh viên xét tốt nghiệp tại IUH là chứng chỉ gì?",
            CHUNKS_TN,
            "Điều kiện xét tốt nghiệp tại IUH bắt buộc sinh viên phải có Chứng chỉ Ứng dụng Công nghệ Thông tin cơ bản theo quy định.",
            ["Điều kiện xét tốt nghiệp bắt buộc", "Chứng chỉ Ứng dụng Công nghệ Thông tin cơ bản"],
            []
        ),
        (
            "Sinh viên K20 chương trình đại trà có được đăng ký học phần Tiếng Anh 2 khi chưa đạt Tiếng Anh 1 không?",
            CHUNKS_TA,
            "Không được phép. Theo quy định về môn tiên quyết tại IUH, sinh viên chương trình đại trà bắt buộc phải Đạt học phần Tiếng Anh 1 mới đủ điều kiện đăng ký học phần Tiếng Anh 2.",
            ["Quy định môn tiên quyết chương trình đại trà", "Tiếng Anh 1 là điều kiện tiên quyết của Tiếng Anh 2", "Bắt buộc Đạt Tiếng Anh 1 mới được đăng ký Tiếng Anh 2"],
            ["1", "2"]
        ),
        (
            "Chương trình tăng cường tiếng Anh (TCTA) tại IUH bao gồm mấy học phần tiếng Anh bắt buộc?",
            CHUNKS_TA,
            "Sinh viên chương trình tăng cường tiếng Anh phải hoàn thành bốn học phần tiếng Anh bắt buộc gồm: Anh văn 1, Anh văn 2, Anh văn 3 và Anh văn 4, tuân thủ nguyên tắc môn học trước - tiên quyết.",
            ["Chương trình tăng cường tiếng Anh (TCTA)", "Gồm 4 học phần bắt buộc: Anh văn 1, 2, 3 và 4", "Bắt buộc đạt học phần trước mới được đăng ký học phần kế tiếp"],
            ["4", "1", "2", "3"]
        ),
        (
            "Sinh viên đã có chứng chỉ B1 quốc tế trước khi nhập học khóa 20 có cần thi sát hạch tiếng Anh đầu vào không?",
            CHUNKS_TA,
            "Sinh viên đã có chứng chỉ tiếng Anh quốc tế từ trình độ B1 (CEFR) hoặc Bậc 3 (Khung năng lực 6 bậc Việt Nam) trở lên cần liên hệ Khoa Ngoại ngữ trước thời gian thi để được miễn thi sát hạch và hỗ trợ giải quyết theo quy định.",
            ["Chứng chỉ quốc tế từ B1 hoặc Bậc 3 trở lên", "Cần liên hệ Khoa Ngoại ngữ trước thời gian tổ chức thi", "Được hỗ trợ giải quyết miễn thi và xếp lớp theo quy định"],
            ["20", "3"]
        ),
        (
            "Hạn nộp đơn phúc khảo bài thi kết thúc học phần tại IUH là bao nhiêu ngày kể từ khi công bố điểm?",
            CHUNKS_PHUCKHAO,
            "Sinh viên có nguyện vọng chấm phúc khảo phải làm đơn đề nghị phúc khảo trong vòng 14 ngày kể từ thời điểm điểm thi học phần được công bố chính thức.",
            ["Thời hạn nộp đơn phúc khảo", "Trong vòng 14 ngày kể từ khi điểm thi được công bố", "Sinh viên nộp đơn cho khoa chủ quản và đóng phí tại Phòng Tài chính - Kế toán"],
            ["14"]
        ),
        (
            "Thủ tục đóng lệ phí phúc khảo bài thi tại IUH được thực hiện ở phòng ban nào?",
            CHUNKS_PHUCKHAO,
            "Sinh viên thực hiện đóng lệ phí phúc khảo trực tiếp tại Phòng Tài chính - Kế toán, sau đó nộp đơn kèm biên lai đóng tiền cho giáo vụ khoa quản lý môn học.",
            ["Đóng lệ phí phúc khảo tại Phòng Tài chính - Kế toán", "Nộp đơn kèm biên lai đóng tiền cho giáo vụ khoa"],
            []
        ),
        (
            "Điểm sau khi phúc khảo thay đổi sẽ được cập nhật lên hệ thống phần mềm nào của nhà trường?",
            CHUNKS_PHUCKHAO,
            "Khi kết quả phúc khảo có sự thay đổi, điểm mới sẽ được Phòng Khảo thí hoặc giảng viên chấm phúc khảo cập nhật trực tiếp trên phần mềm quản lý đào tạo PMT của trường.",
            ["Điểm phúc khảo thay đổi được cập nhật trực tiếp", "Hệ thống phần mềm đào tạo PMT", "Giáo vụ khoa thông báo kết quả cho sinh viên"],
            []
        )
    ]
    
    # 11-20: Nghỉ học tạm thời, bảo lưu, thôi học
    raw_factoids += [
        (
            "Sinh viên xin nghỉ học tạm thời vì nhu cầu cá nhân phải hoàn thành tối thiểu bao nhiêu học kỳ tại IUH?",
            CHUNKS_BAOLUU,
            "Theo quy chế IUH, sinh viên xin nghỉ học tạm thời vì nhu cầu cá nhân phải học ít nhất 1 học kỳ chính thức ở trường và đạt điểm trung bình chung tích lũy (ĐTBCTL) không dưới 2.00 theo thang điểm 4.",
            ["Sinh viên phải học ít nhất 1 học kỳ tại trường", "Điểm trung bình chung tích lũy ĐTBCTL đạt không dưới 2.00 (thang 4)", "Không rơi vào diện bị buộc thôi học hoặc xem xét kỷ luật"],
            ["1", "2.00", "4"]
        ),
        (
            "Thời gian nghỉ học tạm thời tối đa cho mỗi lần và tổng số lần được phép trong một khóa học tại IUH là bao nhiêu?",
            CHUNKS_BAOLUU,
            "Thời gian duyệt cho sinh viên nghỉ học tạm thời tính theo học kỳ chính thức, mỗi lần không vượt quá 6 tháng và không quá 2 lần cho một chương trình đào tạo.",
            ["Thời gian mỗi lần nghỉ không vượt quá 6 tháng (1 học kỳ chính)", "Không quá 2 lần nghỉ tạm thời cho một chương trình học", "Không áp dụng giải quyết nghỉ học tạm thời cho học kỳ hè"],
            ["6", "2", "1"]
        ),
        (
            "Nếu sinh viên nộp đơn xin nghỉ học tạm thời sau khi học kỳ đã diễn ra quá 1 tháng thì có được rút học phí không?",
            CHUNKS_BAOLUU,
            "Không được giải quyết rút học phí. Quy chế quy định rõ nếu sinh viên làm hồ sơ xin nghỉ học tạm thời sau khi học kỳ đã diễn ra quá 1 tháng thì Nhà trường sẽ không giải quyết việc hoàn phí, rút phí.",
            ["Hồ sơ nộp sau khi học kỳ diễn ra quá 1 tháng", "Nhà trường không giải quyết cho hoàn phí hoặc rút học phí"],
            ["1"]
        ),
        (
            "Thời hạn chậm nhất để sinh viên nghỉ học tạm thời nộp đơn xin trở lại học tiếp là khi nào?",
            CHUNKS_BAOLUU,
            "Khi muốn trở lại học tập, chậm nhất một tháng trước khi bắt đầu học kỳ mới, sinh viên phải nộp đơn cho đơn vị đào tạo xác nhận và chuyển về Phòng Đào tạo trình Ban Giám hiệu phê duyệt.",
            ["Sinh viên phải nộp đơn xin trở lại học tiếp", "Thời hạn chậm nhất là 1 tháng trước khi bắt đầu học kỳ mới", "Cần xác nhận của đơn vị đào tạo và phê duyệt của Ban Giám hiệu"],
            ["1"]
        ),
        (
            "Sinh viên bị cảnh báo kết quả học tập khi tổng số tín chỉ nợ đọng từ đầu khóa vượt quá bao nhiêu tín chỉ?",
            CHUNKS_CANHBAO,
            "Sinh viên bị cảnh báo kết quả học tập nếu tổng số tín chỉ nợ đọng từ đầu khóa học vượt quá 24 tín chỉ, hoặc số tín chỉ không đạt trong học kỳ vượt quá 50% khối lượng đăng ký.",
            ["Tổng số tín chỉ nợ đọng từ đầu khóa vượt quá 24 tín chỉ", "Hoặc số tín chỉ không đạt trong học kỳ vượt quá 50% khối lượng đăng ký"],
            ["24", "50"]
        ),
        (
            "Ngưỡng điểm trung bình chung học kỳ (ĐTBCHK) bị cảnh báo học tập ở học kỳ đầu tiên của khóa học là bao nhiêu?",
            CHUNKS_CANHBAO,
            "Ở học kỳ đầu của khóa học, sinh viên sẽ bị cảnh báo kết quả học tập nếu ĐTBCHK đạt dưới 0.80 theo thang điểm 4. Đối với các học kỳ tiếp theo, ngưỡng cảnh báo là dưới 1.00.",
            ["Học kỳ đầu của khóa học bị cảnh báo nếu ĐTBCHK dưới 0.80", "Các học kỳ tiếp theo bị cảnh báo nếu ĐTBCHK dưới 1.00", "Tính theo thang điểm 4"],
            ["0.80", "1.00", "4"]
        ),
        (
            "Sinh viên trình độ năm thứ hai sẽ bị cảnh báo kết quả học tập nếu điểm trung bình tích lũy (ĐTBCTL) dưới bao nhiêu?",
            CHUNKS_CANHBAO,
            "Sinh viên năm thứ hai sẽ bị cảnh báo kết quả học tập nếu ĐTBCTL đạt dưới 1.40 (theo thang điểm 4). Cụ thể các năm: Năm 1 < 1.20; Năm 2 < 1.40; Năm 3 < 1.60; Năm tiếp theo và cuối khóa < 1.80.",
            ["Ngưỡng ĐTBCTL cảnh báo năm 1: dưới 1.20", "Ngưỡng ĐTBCTL cảnh báo năm 2: dưới 1.40", "Ngưỡng ĐTBCTL cảnh báo năm 3: dưới 1.60", "Năm tiếp theo và cuối khóa: dưới 1.80"],
            ["1.40", "1.20", "1.60", "1.80", "4"]
        ),
        (
            "Sinh viên bị cảnh báo kết quả học tập bao nhiêu lần liên tiếp thì sẽ bị ra quyết định buộc thôi học?",
            CHUNKS_CANHBAO,
            "Sinh viên sẽ bị Nhà trường ra quyết định buộc thôi học nếu có số lần cảnh báo kết quả học tập vượt quá 2 lần liên tiếp (tức bị cảnh báo 3 học kỳ liên tiếp).",
            ["Điều kiện buộc thôi học", "Số lần cảnh báo kết quả học tập vượt quá 2 lần liên tiếp", "Tức bị cảnh báo học vụ 3 lần liên tiếp"],
            ["2", "3"]
        ),
        (
            "Trường hợp tự ý bỏ học liên tiếp bao nhiêu học kỳ thì sinh viên IUH sẽ bị xử lý buộc thôi học?",
            CHUNKS_CANHBAO,
            "Theo quy chế, sinh viên tự ý bỏ học 2 học kỳ liên tiếp mà không xin phép và không có quyết định nghỉ học tạm thời sẽ bị xem xét buộc thôi học.",
            ["Tự ý bỏ học 2 học kỳ liên tiếp", "Thuộc trường hợp bị xem xét và ra quyết định buộc thôi học"],
            ["2"]
        ),
        (
            "Chậm nhất bao lâu sau khi có quyết định buộc thôi học, nhà trường sẽ gửi thông báo về địa phương của sinh viên?",
            CHUNKS_CANHBAO,
            "Chậm nhất một tháng sau khi có quyết định buộc thôi học, Phòng Công tác chính trị và Hỗ trợ sinh viên sẽ gửi văn bản thông báo về địa phương theo địa chỉ thường trú đã đăng ký.",
            ["Thông báo buộc thôi học về địa phương", "Thời hạn chậm nhất là 1 tháng sau khi có quyết định", "Gửi theo địa chỉ thường trú sinh viên đăng ký lúc nhập học"],
            ["1"]
        )
    ]

    # 21-35: Học cùng lúc 2 chương trình, chuyển ngành, tín chỉ
    raw_factoids += [
        (
            "Sinh viên được phép đăng ký học cùng lúc hai chương trình (song bằng) tại IUH từ năm học thứ mấy?",
            CHUNKS_SONGBANG,
            "Sinh viên chỉ được đăng ký học chương trình thứ hai kể từ khi đã được xếp trình độ năm thứ hai của chương trình thứ nhất.",
            ["Được phép đăng ký học chương trình thứ hai từ năm học thứ hai của chương trình thứ nhất", "Cần đáp ứng điều kiện về học lực tích lũy"],
            ["2", "1"]
        ),
        (
            "Điều kiện ĐTBCTL tối thiểu để sinh viên đăng ký học song bằng diện đáp ứng ngưỡng bảo đảm chất lượng là bao nhiêu?",
            CHUNKS_SONGBANG,
            "Sinh viên phải có học lực tính theo ĐTBCTL từ 2.50 trở lên (theo thang điểm 4) và đáp ứng ngưỡng bảo đảm chất lượng của chương trình thứ hai trong năm tuyển sinh.",
            ["ĐTBCTL từ 2.50 trở lên theo thang điểm 4", "Đáp ứng ngưỡng bảo đảm chất lượng của chương trình thứ hai trong năm tuyển sinh"],
            ["2.50", "4"]
        ),
        (
            "Nếu trong quá trình học song bằng, ĐTBCTL của chương trình 1 giảm xuống dưới 2.00 thì xử lý như thế nào?",
            CHUNKS_SONGBANG,
            "Nếu điểm trung bình chung tích lũy của chương trình thứ nhất đạt dưới 2.00 (theo thang 4) hoặc sinh viên bị cảnh báo kết quả học tập thì bắt buộc phải dừng học chương trình thứ hai ở học kỳ tiếp theo.",
            ["ĐTBCTL chương trình 1 dưới 2.00 hoặc bị cảnh báo học vụ", "Bắt buộc dừng học chương trình thứ hai ở học kỳ tiếp theo"],
            ["2.00", "4", "1", "2"]
        ),
        (
            "Thời gian tối đa được phép học tập tại trường đối với sinh viên học cùng lúc hai chương trình được tính như thế nào?",
            CHUNKS_SONGBANG,
            "Thời gian tối đa được phép học tập tại Trường đối với sinh viên học cùng lúc hai chương trình là thời gian tối đa quy định cho chương trình thứ nhất.",
            ["Thời gian tối đa học song bằng tính theo thời gian tối đa của chương trình thứ nhất", "Không được kéo dài thêm vượt quá quy định chương trình 1"],
            ["2", "1"]
        ),
        (
            "Sinh viên có thể đăng ký xét tốt nghiệp chương trình thứ hai khi chưa đủ điều kiện tốt nghiệp chương trình một không?",
            CHUNKS_SONGBANG,
            "Không được. Quy chế quy định rõ sinh viên chỉ được đăng ký xét tốt nghiệp chương trình thứ hai nếu đã có đủ điều kiện tốt nghiệp ở chương trình thứ nhất.",
            ["Chỉ được xét tốt nghiệp chương trình thứ hai khi đã đủ điều kiện tốt nghiệp chương trình thứ nhất", "Không được nhận bằng thứ hai trước bằng thứ nhất"],
            ["2", "1"]
        ),
        (
            "Sinh viên IUH được phép xin chuyển ngành đào tạo từ năm học thứ mấy theo quy chế?",
            CHUNKS_BAOLUU,
            "Sinh viên chỉ được xin chuyển ngành đào tạo từ năm học thứ hai trở đi (trừ năm học cuối, tính theo thời gian học tập chính thức).",
            ["Chuyển ngành theo nhu cầu cá nhân áp dụng từ năm học thứ hai trở đi", "Không giải quyết chuyển ngành ở năm học cuối khóa"],
            ["2"]
        ),
        (
            "Điều kiện điểm trúng tuyển khi sinh viên làm thủ tục xin chuyển ngành đào tạo tại IUH là gì?",
            CHUNKS_BAOLUU,
            "Sinh viên phải có kết quả xét tuyển đầu vào của ngành đang học không thấp hơn điểm trúng tuyển của ngành xin chuyển đến trong cùng năm tuyển sinh, và không thuộc diện buộc thôi học hoặc kỷ luật từ cảnh cáo trở lên.",
            ["Điểm xét tuyển đầu vào không thấp hơn điểm trúng tuyển ngành chuyển đến", "Xét theo cùng năm tuyển sinh và bậc đào tạo", "Không bị kỷ luật từ cảnh cáo trở lên và không thuộc diện buộc thôi học"],
            []
        ),
        (
            "Trong suốt khóa học tại IUH, sinh viên được xét chuyển ngành đào tạo tối đa bao nhiêu lần?",
            CHUNKS_BAOLUU,
            "Sinh viên chỉ được xem xét chuyển ngành đào tạo một lần duy nhất trong suốt toàn bộ khóa học tại trường.",
            ["Chỉ được xét chuyển ngành học một lần trong suốt khóa học", "Bảo lưu và chuyển điểm các học phần có khối lượng tương đương"],
            ["1"]
        ),
        (
            "Sinh viên chương trình tăng cường tiếng Anh (TCTA) có được xin chuyển sang chương trình đại trà không?",
            CHUNKS_BAOLUU,
            "Không được phép. Quy chế đào tạo IUH quy định rõ: Sinh viên bậc đại học chương trình tăng cường tiếng Anh không được xin chuyển sang bậc đại học chương trình đại trà của Trường.",
            ["Sinh viên chương trình TCTA không được chuyển sang chương trình đại trà", "Chiều ngược lại từ đại trà sang TCTA được xem xét sau học kỳ đầu"],
            []
        ),
        (
            "Sinh viên học tại Phân hiệu Quảng Ngãi theo chương trình 2+2 sẽ chuyển về trụ sở chính TP.HCM vào thời điểm nào?",
            CHUNKS_BAOLUU,
            "Sinh viên trúng tuyển tại Phân hiệu theo chương trình 2+2, sau khi kết thúc năm học thứ hai, sẽ được làm thủ tục chuyển từ Phân hiệu về Trụ sở chính tại TP. Hồ Chí Minh để tiếp tục học tập.",
            ["Chương trình liên kết cơ sở 2+2 Phân hiệu Quảng Ngãi", "Chuyển về trụ sở chính TP.HCM sau khi hoàn thành năm học thứ hai", "Vào học đúng chuyên ngành và khóa tuyển sinh tương ứng"],
            ["2"]
        ),
        (
            "Tổng số tín chỉ đào tạo đối với khối ngành Kỹ thuật - Công nghệ hệ Đại học chính quy tại IUH là bao nhiêu tín chỉ?",
            CHUNKS_CTDT,
            "Theo khung chương trình đào tạo IUH, hệ Đại học chính quy khối ngành Kỹ thuật - Công nghệ yêu cầu tích lũy 163 tín chỉ (khối Kinh tế - Luật - Ngoại ngữ là 140 tín chỉ).",
            ["Khối Kỹ thuật - Công nghệ Đại học chính quy tích lũy 163 tín chỉ", "Khối Kinh tế - Luật - Ngoại ngữ tích lũy 140 tín chỉ"],
            ["163", "140"]
        ),
        (
            "Khối ngành Kỹ thuật - Công nghệ thuộc chương trình tăng cường tiếng Anh (TCTA) yêu cầu tổng cộng bao nhiêu tín chỉ?",
            CHUNKS_CTDT,
            "Chương trình tăng cường tiếng Anh bậc đại học chính quy khối Kỹ thuật - Công nghệ yêu cầu tổng khối lượng tích lũy là 174 tín chỉ (khối Kinh tế là 151 tín chỉ).",
            ["Chương trình TCTA khối Kỹ thuật - Công nghệ: 174 tín chỉ", "Chương trình TCTA khối Kinh tế: 151 tín chỉ"],
            ["174", "151"]
        ),
        (
            "Môn học 'Phát triển ứng dụng' (mã 2501657) ngành Khoa học máy tính K20 yêu cầu học phần tiên quyết nào?",
            CHUNKS_KHMT,
            "Học phần 'Phát triển ứng dụng' (mã 2501657, 3 tín chỉ) yêu cầu học phần tiên quyết (b) là môn có mã học phần 2501625.",
            ["Môn Phát triển ứng dụng mã học phần 2501657", "Số tín chỉ là 3 (2 lý thuyết, 2 thực hành)", "Học phần tiên quyết có mã 2501625"],
            ["2501657", "2501625", "3"]
        ),
        (
            "Môn học 'Đồ họa máy tính' thuộc nhóm tự chọn ngành Khoa học máy tính K20 có mã môn học là gì và mấy tín chỉ?",
            CHUNKS_KHMT,
            "Môn học 'Đồ họa máy tính' (Computer Graphics) ngành Khoa học máy tính có mã môn học 2501804 và khối lượng 3 tín chỉ (2 lý thuyết, 2 thực hành).",
            ["Môn Đồ họa máy tính ngành KHMT", "Mã môn học 2501804", "Khối lượng 3 tín chỉ"],
            ["2501804", "3"]
        ),
        (
            "Môn 'Quản lý dự án CNTT' trong chương trình Khoa học máy tính K20 có mã học phần là bao nhiêu?",
            CHUNKS_KHMT,
            "Môn 'Quản lý dự án CNTT' (IT Project management) trong khung chương trình KHMT K20 có mã học phần là 2501648, thời lượng 3 tín chỉ.",
            ["Môn Quản lý dự án CNTT", "Mã học phần 2501648", "Thời lượng 3 tín chỉ"],
            ["2501648", "3"]
        )
    ]

    # 36-60: Đăng ký học phần, portal, email, LMS, miễn giảm học phí
    raw_factoids += [
        (
            "Học kỳ đầu tiên khi mới nhập học tại IUH, việc đăng ký môn học được thực hiện như thế nào?",
            CHUNKS_DKHP,
            "Ở học kỳ đầu tiên, Nhà trường sẽ tự động đăng ký áp cứng các môn học tương ứng trong niên giám khóa học cho tân sinh viên, sinh viên không cần tự đăng ký thủ công.",
            ["Học kỳ đầu tiên Nhà trường đăng ký áp cứng các môn học theo niên giám", "Từ học kỳ 2 trở đi trường áp cứng các môn bắt buộc và sinh viên tự đăng ký môn tự chọn"],
            ["1", "2"]
        ),
        (
            "Sinh viên IUH đăng ký các lớp học phần tự chọn và điều chỉnh lịch học qua trang web nào?",
            CHUNKS_DKHP,
            "Sinh viên thực hiện đăng ký học phần, rút bớt hoặc đăng ký bổ sung học phần trực tuyến qua Cổng đăng ký học phần tại địa chỉ website https://dkhp.iuh.edu.vn.",
            ["Website đăng ký học phần chính thức: https://dkhp.iuh.edu.vn", "Đăng nhập bằng mã số sinh viên và mật khẩu Cổng thông tin sinh viên"],
            []
        ),
        (
            "Định dạng địa chỉ thư điện tử (Email - IUH) được cấp cho sinh viên gồm những thành phần nào?",
            CHUNKS_DKHP,
            "Sinh viên IUH được cấp tài khoản email trường có cấu trúc chuẩn: mssv.ten@student.iuh.edu.vn, được sử dụng trong suốt quá trình học tập tại trường.",
            ["Định dạng email sinh viên: mssv.ten@student.iuh.edu.vn", "Sử dụng cho các thông báo học vụ, Microsoft 365, Teams và xác thực portal"],
            []
        ),
        (
            "Mật khẩu mặc định khi đăng nhập lần đầu tiên vào Hệ thống học tập trực tuyến LMS IUH là gì?",
            CHUNKS_DKHP,
            "Khi đăng nhập lần đầu tiên vào hệ thống LMS (https://lms.iuh.edu.vn), tài khoản là Mã số sinh viên và mật khẩu mặc định là 1111. Sinh viên bắt buộc phải đổi mật khẩu và cập nhật email sau lần đầu.",
            ["Hệ thống học tập trực tuyến lms.iuh.edu.vn", "Tài khoản là MSSV", "Mật khẩu mặc định lần đầu là 1111"],
            ["1111"]
        ),
        (
            "Mật khẩu mặc định đăng nhập lần đầu vào Cổng thông tin sinh viên (sv.iuh.edu.vn) có định dạng như thế nào?",
            CHUNKS_DKHP,
            "Mật khẩu mặc định lần đầu vào Cổng thông tin sinh viên là ngày tháng năm sinh theo định dạng 8 chữ số DDMMYYYY (Ví dụ: sinh ngày 02/02/2006 thì mật khẩu là 02022006).",
            ["Tài khoản đăng nhập là Mã số sinh viên", "Mật khẩu mặc định lần đầu là ngày tháng năm sinh định dạng DDMMYYYY"],
            ["8"]
        ),
        (
            "Hồ sơ xin miễn giảm học phí cho sinh viên người dân tộc thiểu số rất ít người cần giấy tờ pháp lý nào?",
            CHUNKS_HOCPHI,
            "Theo Hướng dẫn 05/2025 tại IUH, hồ sơ miễn giảm học phí cho sinh viên dân tộc thiểu số rất ít người vùng khó khăn bao gồm Đơn đề nghị miễn giảm học phí và Bản sao công chứng giấy khai sinh.",
            ["Căn cứ Hướng dẫn 05/2025/HD-ĐHCN", "Đơn đề nghị miễn giảm học phí theo mẫu của trường", "Bản sao giấy khai sinh công chứng"],
            ["05", "2025"]
        ),
        (
            "Chế độ miễn giảm học phí tại IUH có áp dụng đối với các học phần sinh viên đăng ký học lại hoặc cải thiện không?",
            CHUNKS_HOCPHI,
            "Không áp dụng. Nhà trường quy định chế độ miễn, giảm học phí chỉ áp dụng đối với các môn học được đăng ký học lần đầu tiên theo chương trình khung, không áp dụng cho các học phần học lại, học cải thiện điểm.",
            ["Chỉ áp dụng miễn giảm học phí cho môn học lần đầu", "Không áp dụng cho môn học lại hoặc học cải thiện điểm"],
            []
        ),
        (
            "Sinh viên đại học chính quy IUH cần đạt điểm trung bình tích lũy toàn khóa (CPA) tối thiểu bao nhiêu để được xét tốt nghiệp?",
            CHUNKS_TN,
            "Sinh viên phải đạt Điểm trung bình tích lũy toàn khóa học (CPA) từ 2.00 trở lên (tính theo thang điểm 4) để đủ điều kiện xét và công nhận tốt nghiệp.",
            ["Điểm trung bình tích lũy toàn khóa đạt từ 2.00 trở lên", "Tính theo thang điểm 4", "Không trong thời gian bị kỷ luật đình chỉ học tập"],
            ["2.00", "4"]
        ),
        (
            "Thời gian học tập tối đa cho sinh viên bậc Đại học chính quy khóa chuẩn 4 năm tại IUH là bao nhiêu năm?",
            CHUNKS_CTDT,
            "Thời gian học tập tối đa đối với sinh viên đại học chính quy (kế hoạch chuẩn 4 năm) theo Quy chế đào tạo tín chỉ là không quá 2 lần thời gian thiết kế tiêu chuẩn, tức tối đa 8 năm.",
            ["Thời gian kế hoạch chuẩn đào tạo đại học là 4 năm", "Thời gian tối đa được phép học tập tại trường là 8 năm (không quá 2 lần thời gian thiết kế)"],
            ["4", "8", "2"]
        ),
        (
            "Sinh viên khóa 2021 trở về sau muốn nộp chứng chỉ tiếng Anh quốc tế tương đương chuẩn B1 thì có thể nộp loại chứng chỉ nào?",
            CHUNKS_TA,
            "Sinh viên có thể nộp chứng chỉ tiếng Anh VSTEP bậc 3 (Bộ GD&ĐT), chứng chỉ CEFR B1, TOEIC 4 kỹ năng (nghe đọc đạt ngưỡng tương đương B1 ~450-500), IELTS từ 4.5 trở lên được công nhận theo bảng quy đổi tương đương của trường.",
            ["Chứng chỉ VSTEP Bậc 3", "Chứng chỉ CEFR B1", "IELTS từ 4.5 trở lên hoặc TOEIC theo bảng quy đổi tương đương của trường"],
            ["2021", "3", "4.5", "450"]
        ),
        (
            "Sinh viên năm thứ ba tại IUH sẽ nhận cảnh báo kết quả học tập khi điểm tích lũy ĐTBCTL đạt dưới mức bao nhiêu?",
            CHUNKS_CANHBAO,
            "Sinh viên năm thứ ba sẽ bị cảnh báo kết quả học tập nếu điểm trung bình chung tích lũy ĐTBCTL đạt dưới 1.60 theo thang điểm 4.",
            ["Ngưỡng cảnh báo học vụ sinh viên năm 3", "ĐTBCTL dưới 1.60 tính theo thang điểm 4"],
            ["1.60", "4", "3"]
        ),
        (
            "Điều kiện về số tín chỉ đăng ký tối thiểu trong một học kỳ chính để được xét học bổng khuyến khích học tập tại IUH là bao nhiêu?",
            CHUNKS_CTDT,
            "Sinh viên phải đăng ký học và tích lũy tối thiểu 14 tín chỉ trong học kỳ chính đó, không tính các học phần Giáo dục thể chất và Giáo dục quốc phòng để đủ điều kiện xét học bổng khuyến khích học tập.",
            ["Đăng ký tối thiểu 14 tín chỉ trong học kỳ chính", "Không tính GDQP và GDTC", "Không có học phần nào bị điểm F trong kỳ"],
            ["14"]
        ),
        (
            "Sinh viên có điểm rèn luyện đạt 85 điểm và điểm GPA 3.45, không nợ môn, thì được xếp học bổng loại gì?",
            CHUNKS_CTDT,
            "Sinh viên đạt học bổng loại Giỏi. Tiêu chuẩn học bổng loại Giỏi tại IUH yêu cầu ĐTBCHK từ 3.20 đến 3.59 (thang 4) và điểm rèn luyện đạt từ 80 đến 89 điểm (loại Tốt).",
            ["GPA 3.45 thuộc khoảng 3.20 - 3.59 (Giỏi)", "Điểm rèn luyện 85 thuộc loại Tốt (80 - 89 điểm)", "Đạt danh hiệu Học bổng loại Giỏi"],
            ["85", "3.45", "3.20", "3.59", "80", "89"]
        ),
        (
            "Môn học 'Tương tác người máy' ngành Khoa học máy tính K20 có mã môn học là gì?",
            CHUNKS_KHMT,
            "Môn học 'Tương tác người máy' (Human Computer Interaction) trong chương trình đào tạo KHMT K20 có mã môn học là 2501428, khối lượng 3 tín chỉ.",
            ["Môn Tương tác người máy (Human Computer Interaction)", "Mã môn học 2501428", "Khối lượng 3 tín chỉ lý thuyết"],
            ["2501428", "3"]
        ),
        (
            "Sinh viên bị kỷ luật đình chỉ học tập có được đăng ký môn học và xét tốt nghiệp trong kỳ đó không?",
            CHUNKS_TN,
            "Không được. Sinh viên đang trong thời gian bị thi hành kỷ luật ở mức đình chỉ học tập không đủ điều kiện xét tốt nghiệp và không được tham gia đăng ký học phần trong thời gian đình chỉ.",
            ["Điều kiện tốt nghiệp yêu cầu không trong thời gian kỷ luật đình chỉ học tập", "Bị đình chỉ học tập sẽ tạm dừng toàn bộ quyền lợi học vụ trong kỳ"],
            []
        ),
        (
            "Điểm đánh giá rèn luyện sinh viên IUH được phân loại thành mấy mức và mức Tốt từ bao nhiêu điểm?",
            CHUNKS_CTDT,
            "Điểm rèn luyện sinh viên phân thành 6 mức: Xuất sắc (90-100), Tốt (80-89), Khá (65-79), Trung bình (50-64), Yếu (35-49), Kém (<35). Mức Tốt là từ 80 đến 89 điểm.",
            ["Phân loại điểm rèn luyện sinh viên", "Mức Tốt từ 80 đến 89 điểm", "Mức Xuất sắc từ 90 đến 100 điểm"],
            ["6", "80", "89", "90", "100"]
        ),
        (
            "Nếu sinh viên nộp đơn xin phúc khảo nhưng điểm sau phúc khảo bị giảm xuống thì lấy điểm nào?",
            CHUNKS_PHUCKHAO,
            "Theo quy chế khảo thí, điểm được công nhận chính thức là điểm chấm phúc khảo cuối cùng của Hội đồng/Giảng viên chấm phúc khảo, dù điểm tăng lên hay giảm xuống so với điểm ban đầu.",
            ["Điểm chấm phúc khảo là điểm kết luận chính thức", "Điểm sau phúc khảo thay thế điểm ban đầu"],
            []
        ),
        (
            "Sinh viên có thể hủy học phần đã áp cứng trong đợt đăng ký môn học không?",
            CHUNKS_DKHP,
            "Có được phép. Sinh viên có thể tự do hủy học phần bắt buộc đã được nhà trường áp cứng và đăng ký bổ sung các học phần khác nếu có nhu cầu và phù hợp lộ trình đào tạo.",
            ["Sinh viên được quyền hủy học phần bắt buộc đã áp cứng", "Được đăng ký bổ sung học phần khác khi cổng đăng ký mở"],
            []
        ),
        (
            "Khoa Ngoại ngữ IUH nằm ở tòa nhà nào tại cơ sở chính số 12 Nguyễn Văn Bảo?",
            CHUNKS_TA,
            "Khoa Ngoại ngữ và Văn phòng các đơn vị đào tạo ngoại ngữ tại cơ sở chính 12 Nguyễn Văn Bảo, Phường 4, Quận Gò Vấp nằm tại Tòa nhà B của trường.",
            ["Địa chỉ cơ sở chính: 12 Nguyễn Văn Bảo, P.4, Q. Gò Vấp", "Khoa Ngoại ngữ đặt tại Tòa nhà B"],
            ["12", "4"]
        ),
        (
            "Sinh viên có chứng chỉ Giáo dục Quốc phòng và Giáo dục Thể chất là điều kiện bắt buộc để làm gì?",
            CHUNKS_TN,
            "Chứng chỉ Giáo dục Quốc phòng và Giáo dục Thể chất là điều kiện bắt buộc để sinh viên đại học chính quy được xét và cấp bằng tốt nghiệp đại học tại IUH.",
            ["Chứng chỉ GDQP và GDTC là điều kiện bắt buộc xét tốt nghiệp", "Không tính điểm vào điểm trung bình tích lũy CPA"],
            []
        ),
        (
            "Môn học 'Tiếp thị điện tử' trong chương trình Khoa học máy tính K20 có mã môn học là gì?",
            CHUNKS_KHMT,
            "Môn học 'Tiếp thị điện tử' (E-marketing) có mã môn học là 2501544, khối lượng 3 tín chỉ (2 lý thuyết, 2 thực hành).",
            ["Môn Tiếp thị điện tử", "Mã môn học 2501544", "3 tín chỉ"],
            ["2501544", "3"]
        ),
        (
            "Sinh viên thuộc diện con thương binh, liệt sĩ được hỗ trợ miễn giảm học phí theo nghị định nào của Chính phủ?",
            CHUNKS_HOCPHI,
            "Sinh viên là con của liệt sĩ, thương binh, bệnh binh được hưởng chế độ miễn giảm học phí theo Nghị định 81/2021/NĐ-CP của Chính phủ và Hướng dẫn số 05/2025 của trường.",
            ["Căn cứ Nghị định số 81/2021/NĐ-CP của Chính phủ", "Hướng dẫn số 05/2025/HD-ĐHCN của trường", "Đối tượng thân nhân người có công với cách mạng"],
            ["81", "2021", "05", "2025"]
        ),
        (
            "Học phần thay thế tốt nghiệp đối với sinh viên không đủ điều kiện làm khóa luận tốt nghiệp cần tích lũy mấy tín chỉ?",
            CHUNKS_CTDT,
            "Sinh viên không làm khóa luận tốt nghiệp phải đăng ký học các học phần chuyên môn thay thế tốt nghiệp với tổng khối lượng tương đương khóa luận là 6 đến 10 tín chỉ theo quy định của từng ngành.",
            ["Học phần chuyên môn thay thế khóa luận tốt nghiệp", "Khối lượng tích lũy tương đương khóa luận (6 đến 10 tín chỉ)"],
            ["6", "10"]
        ),
        (
            "Hệ đào tạo Đại học Kỹ sư / Cử nhân tài năng tại IUH khối ngành Kỹ thuật yêu cầu tích lũy bao nhiêu tín chỉ?",
            CHUNKS_CTDT,
            "Hệ Đại học chính quy chương trình Kỹ sư/Cử nhân tài năng khối Kỹ thuật - Công nghệ yêu cầu tích lũy 163 tín chỉ và các chuẩn đầu ra nâng cao tương ứng.",
            ["Chương trình Kỹ sư/Cử nhân tài năng khối Kỹ thuật", "Tích lũy 163 tín chỉ"],
            ["163"]
        ),
        (
            "Sinh viên có thể đăng ký học cải thiện điểm đối với các học phần có điểm chữ là bao nhiêu?",
            CHUNKS_DKHP,
            "Sinh viên được phép đăng ký học cải thiện điểm đối với các học phần đã đạt điểm D, D+, C để nâng cao điểm trung bình tích lũy. Điểm học phần mới sẽ thay thế cho điểm cũ khi tính CPA.",
            ["Được đăng ký học cải thiện điểm với môn đã đạt điểm D, D+, C", "Điểm mới thay thế điểm cũ khi tính điểm trung bình tích lũy"],
            []
        )
    ]

    for idx, (q, chunks, ans, facts, nums) in enumerate(raw_factoids, start=1):
        sample_id = f"IUH_EVAL_{idx:03d}"
        data.append({
            "id": sample_id,
            "subset": "POLICY_FACTOID",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    return data
