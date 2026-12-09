#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Engine 3: Combinatorial Entity-Swap Generator
=============================================
Sinh 50 mẫu Semantic Cache (25 cặp Positive Paraphrase + 25 cặp Hard Negative Trap):
- Nhóm 3A (SEMANTIC_CACHE_POSITIVE): expected_cache_hit = True
  Hai câu hỏi khác nhau về văn phong (từ lóng sinh viên, viết tắt ĐH CQ, CLC, ĐRL, CPA, PDT, CTSV,
  cấu trúc đảo ngữ) nhưng cùng chung 1 mục đích học vụ.
- Nhóm 3B (SEMANTIC_CACHE_NEGATIVE): expected_cache_hit = False
  Hai câu hỏi trùng khớp cú pháp >90% nhưng bị tráo đổi đúng 1 thực thể bản lề (K20 vs K21,
  Cảnh báo 1 vs 3, Học kỳ chính vs Học kỳ hè, Giảm 70% vs 50%, B+ vs C+, 140 TC vs 150 TC).
"""

from typing import Dict, List, Any

CHUNKS_TA = ["6cdfa0e270b677c4d0b6dd2a307aa65b", "ade480195767f493711922925e194ff0"]
CHUNKS_BAOLUU = ["81becd845be961cc7c7b89a73565001f", "f4b009a6f765822310cd2bedd70fc92b"]
CHUNKS_CANHBAO = ["b9ace7460fbb3af2ef0151017432169a", "f8a105f5359c71d785fd496c21cd6fcd"]
CHUNKS_HOCPHI = ["e249554e906426c23f319c267f478123", "ce1de629825b018124293c2874107d72"]
CHUNKS_DKHP = ["1ea76cd0009e206ba3bf239574d178d4", "a39950fe8df7d0c7f20b3b80df988c07"]
CHUNKS_DIEM = ["b5cb5496738fb65ebb2da3287adac6dd", "7c56f42133c7a7aee609ab96cd96efeb"]
CHUNKS_CTDT = ["634b34e32649b395d664dcbd76c58c80", "69b6af24b58d4b26572cf413f2113ecb"]


def get_engine3_positive_cache_samples() -> List[Dict[str, Any]]:
    """Tạo 25 cặp câu hỏi tương đương ngữ nghĩa (HIT L2 Cache)."""
    pairs = [
        (
            "Em muốn đăng ký học cùng lúc hai chương trình đào tạo tại IUH thì điều kiện CPA là bao nhiêu?",
            "Điều kiện điểm trung bình tích lũy để sinh viên ĐH CQ đăng ký học song bằng ở IUH là mấy phẩy ạ?",
            CHUNKS_DIEM,
            "Theo Quy chế đào tạo của IUH, để đăng ký học cùng lúc hai chương trình đào tạo (học song bằng), sinh viên phải hoàn thành ít nhất học kỳ thứ nhất của năm học thứ nhất, có điểm trung bình chung tích lũy (CPA) từ 2.50 trở lên (theo thang điểm 4) và không bị cảnh báo học tập.",
            ["Học song bằng yêu cầu hoàn thành ít nhất học kỳ 1 năm thứ nhất", "CPA tích lũy từ 2.50 trở lên", "Không bị cảnh báo học tập"],
            ["2.50", "song bằng", "năm thứ nhất"]
        ),
        (
            "Phòng Công tác sinh viên (CTSV) IUH làm việc ở tòa nhà nào tại cơ sở chính Gò Vấp?",
            "Cho mình hỏi văn phòng tiếp sinh viên của ban CTSV nằm ở dãy nhà nào trong trường ĐH Công nghiệp vậy?",
            CHUNKS_BAOLUU,
            "Tại cơ sở chính (Số 12 Nguyễn Văn Bảo, Phường 4, Quận Gò Vấp), Phòng Công tác Chính trị và Hỗ trợ Sinh viên (CTSV) đặt tại Tầng trệt Nhà E để tiếp nhận và giải quyết các thủ tục cho người học.",
            ["Phòng CTSV đặt tại cơ sở chính Gò Vấp", "Vị trí tại Tầng trệt Nhà E"],
            ["Nhà E", "Gò Vấp", "CTSV"]
        ),
        (
            "Làm thế nào để sinh viên xin cấp bảng điểm học tập trực tuyến tại sv.iuh.edu.vn?",
            "Thủ tục đăng ký in bảng điểm kết quả học tập online trên cổng thông tin sinh viên IUH thực hiện ra sao?",
            CHUNKS_BAOLUU,
            "Sinh viên đăng nhập cổng thông tin https://sv.iuh.edu.vn, chọn mục 'Dịch vụ trực tuyến' -> 'Đăng ký cấp bảng điểm', chọn loại bảng điểm (tiếng Việt/tiếng Anh, có dấu xác nhận), thanh toán lệ phí trực tuyến và nhận tại bộ phận Một cửa hoặc qua bưu điện.",
            ["Đăng nhập cổng sv.iuh.edu.vn chọn Dịch vụ trực tuyến", "Thanh toán lệ phí online và nhận kết quả tại Một cửa hoặc chuyển phát"],
            ["sv.iuh.edu.vn", "Dịch vụ trực tuyến", "bảng điểm"]
        ),
        (
            "Sinh viên bị mất thẻ sinh viên IUH thì phải đến đâu để làm lại thẻ mới?",
            "Em bị rơi mất thẻ SV ĐH Công nghiệp TP.HCM, quy trình xin cấp lại thẻ sinh viên như thế nào?",
            CHUNKS_BAOLUU,
            "Sinh viên đến trực tiếp Phòng Quản trị hoặc Phòng Công tác sinh viên (Nhà E) khai báo mất thẻ, nộp đơn xin cấp lại thẻ sinh viên kèm theo ảnh thẻ 3x4 và lệ phí làm lại phôi thẻ theo quy định.",
            ["Khai báo mất thẻ tại Phòng CTSV hoặc bộ phận Một cửa Nhà E", "Nộp đơn cấp lại kèm ảnh 3x4 và lệ phí làm lại phôi"],
            ["thẻ sinh viên", "Nhà E", "3x4"]
        ),
        (
            "Thời gian nghỉ học tạm thời (bảo lưu) tối đa cho mỗi lần là bao lâu?",
            "Mỗi đợt xin bảo lưu kết quả học tập ở IUH được nghỉ nhiều nhất mấy tháng vậy bot?",
            CHUNKS_BAOLUU,
            "Theo Quy chế đào tạo IUH, thời gian nghỉ học tạm thời (bảo lưu) vì nhu cầu cá nhân mỗi lần không quá 06 tháng (tương đương 01 học kỳ chính) và tổng thời gian nghỉ trong toàn khóa học không được vượt quá số lần quy định.",
            ["Mỗi lần bảo lưu tối đa 06 tháng (1 học kỳ chính)", "Tổng số lần không vượt quá quy định toàn khóa"],
            ["06 tháng", "6", "bảo lưu"]
        ),
        (
            "Sinh viên có điểm rèn luyện (ĐRL) dưới 50 điểm trong học kỳ thì bị xếp loại gì?",
            "Kỳ này em bị dưới 50 điểm rèn luyện thì phân loại rèn luyện là Kém đúng không ad?",
            CHUNKS_DIEM,
            "Chính xác. Theo Quy chế đánh giá kết quả rèn luyện của IUH: Điểm rèn luyện từ 90 đến 100 xếp loại Xuất sắc, từ 80 đến 89 loại Tốt, từ 65 đến 79 loại Khá, từ 50 đến 64 loại Trung bình, và dưới 50 điểm bị xếp loại Kém.",
            ["ĐRL dưới 50 điểm bị xếp loại Kém", "Thang điểm rèn luyện phân thành Xuất sắc, Tốt, Khá, Trung bình, Kém"],
            ["50", "Kém", "ĐRL"]
        ),
        (
            "Học phần thực tập tốt nghiệp ngành CNTT tại IUH có thời lượng mấy tín chỉ?",
            "Thời lượng tín chỉ của môn Thực tập tốt nghiệp khoa Công nghệ thông tin là bao nhiêu vậy ạ?",
            CHUNKS_CTDT,
            "Theo chương trình đào tạo chuẩn khối ngành Công nghệ thông tin tại IUH, học phần Thực tập tốt nghiệp (hoặc Thực tập doanh nghiệp) có khối lượng thường là 5 tín chỉ được thực hiện tại các doanh nghiệp đối tác.",
            ["Thực tập tốt nghiệp ngành CNTT gồm 5 tín chỉ", "Thời gian thực tập toàn thời gian tại doanh nghiệp"],
            ["5", "CNTT", "Thực tập tốt nghiệp"]
        ),
        (
            "Em muốn nộp đơn phúc khảo bài thi kết thúc học phần thì phải nộp trong bao lâu sau khi công bố điểm?",
            "Thời hạn nhận đơn xin phúc khảo điểm thi học kỳ của Phòng Khảo thí IUH là mấy ngày kể từ ngày có kết quả?",
            CHUNKS_DIEM,
            "Sinh viên nộp đơn xin chấm phúc khảo trong thời hạn 07 ngày làm việc kể từ ngày Phòng Khảo thí và Đảm bảo chất lượng công bố điểm thi chính thức trên cổng thông tin sinh viên.",
            ["Thời hạn nộp đơn phúc khảo là 07 ngày làm việc", "Tính từ ngày công bố điểm thi chính thức trên portal"],
            ["07", "7 ngày", "phúc khảo", "Phòng Khảo thí"]
        ),
        (
            "Sinh viên năm nhất có bắt buộc phải tham gia học Giáo dục Quốc phòng và An ninh (GDQP) không?",
            "Học phần GDQP&AN có phải môn điều kiện bắt buộc để tốt nghiệp tại ĐH Công nghiệp TP.HCM không bot?",
            CHUNKS_CTDT,
            "Giáo dục Quốc phòng và An ninh (GDQP&AN) là khối kiến thức bắt buộc theo quy định của Bộ Giáo dục và Đào tạo và IUH. Chứng chỉ GDQP&AN là điều kiện tiên quyết bắt buộc để được xét công nhận tốt nghiệp ra trường.",
            ["GDQP&AN là học phần bắt buộc đối với toàn bộ sinh viên chính quy", "Chứng chỉ GDQP&AN là điều kiện cần để được cấp bằng tốt nghiệp"],
            ["GDQP", "bắt buộc", "tốt nghiệp"]
        ),
        (
            "Cách đăng ký xét miễn học phần Giáo dục thể chất (GDTC) khi sinh viên là vận động viên?",
            "Vận động viên đạt huy chương thể thao cấp tỉnh/quốc gia có được miễn học môn thể dục ở IUH không?",
            CHUNKS_CTDT,
            "Sinh viên là vận động viên đạt đẳng cấp quốc gia hoặc đạt huy chương tại các giải vô địch thể thao cấp tỉnh/toàn quốc được Nhà trường xét miễn học và miễn thi các học phần Giáo dục thể chất tương ứng khi nộp đầy đủ hồ sơ minh chứng về Trung tâm GDTC&QP.",
            ["Được xét miễn các học phần GDTC khi có chứng nhận vận động viên cấp tỉnh/quốc gia", "Nộp hồ sơ minh chứng về Trung tâm GDTC&QP"],
            ["GDTC", "vận động viên", "miễn học"]
        ),
        (
            "Điểm trung bình tích lũy CPA để tốt nghiệp loại Giỏi tại IUH là bao nhiêu?",
            "Để ra trường với tấm bằng Đại học loại Giỏi ở IUH thì cần CPA tối thiểu mấy chấm vậy ad?",
            CHUNKS_DIEM,
            "Để được công nhận tốt nghiệp loại Giỏi tại IUH, sinh viên cần đạt điểm trung bình chung tích lũy toàn khóa (CPA) từ 3.20 đến 3.59 (theo thang điểm 4), đồng thời không bị hạ bậc xếp loại do vi phạm kỷ luật hoặc nợ môn cải thiện quá tỷ lệ quy định.",
            ["CPA tốt nghiệp loại Giỏi từ 3.20 đến 3.59 thang 4", "Không bị hạ bậc do kỷ luật hoặc học lại quá hạn mức"],
            ["3.20", "3.59", "loại Giỏi", "CPA"]
        ),
        (
            "Học kỳ hè tại IUH sinh viên được phép đăng ký tối đa bao nhiêu tín chỉ?",
            "Số lượng tín chỉ lớn nhất mà một sinh viên có thể đăng ký trong học kỳ phụ (kỳ hè) là mấy TC?",
            CHUNKS_DKHP,
            "Theo Quy chế đào tạo tín chỉ IUH, trong học kỳ phụ (học kỳ hè), sinh viên được đăng ký học tối đa không quá 12 tín chỉ.",
            ["Học kỳ hè đăng ký tối đa 12 tín chỉ", "Học kỳ phụ dùng để trả nợ môn hoặc học vượt"],
            ["12", "kỳ hè", "tối đa"]
        ),
        (
            "Sinh viên được phép nợ tối đa bao nhiêu tín chỉ trước khi bị cảnh báo kết quả học tập?",
            "Quy định về hạn mức tổng số tín chỉ nợ đọng từ đầu khóa học của sinh viên IUH là bao nhiêu?",
            CHUNKS_CANHBAO,
            "Sinh viên có tổng số tín chỉ nợ đọng (chưa hoàn thành hoặc điểm F) từ đầu khóa học vượt quá 24 tín chỉ sẽ chính thức bị cảnh báo kết quả học tập.",
            ["Tổng số tín chỉ nợ đọng cho phép không quá 24 tín chỉ", "Vượt quá 24 TC sẽ bị xử lý cảnh báo học vụ"],
            ["24", "nợ đọng", "cảnh báo"]
        ),
        (
            "Khoa Ngoại ngữ IUH nằm ở dãy nhà nào trong khuôn viên trường?",
            "Cho em hỏi địa chỉ văn phòng Khoa Ngoại ngữ tại cơ sở Gò Vấp nằm ở tầng mấy toà nhà nào ạ?",
            CHUNKS_TA,
            "Văn phòng Khoa Ngoại ngữ Trường Đại học Công nghiệp TP.HCM đặt tại Tầng 2 Nhà B (Cơ sở chính: 12 Nguyễn Văn Bảo, Gò Vấp, TP.HCM).",
            ["Khoa Ngoại ngữ đặt tại Tầng 2 Nhà B", "Cơ sở chính 12 Nguyễn Văn Bảo Gò Vấp"],
            ["Nhà B", "Tầng 2", "Khoa Ngoại ngữ"]
        ),
        (
            "Sinh viên diện gia đình chính sách được hoàn trả tiền học phí vào tài khoản nào?",
            "Trường ĐH Công nghiệp chuyển tiền trợ cấp miễn giảm học phí cho SV qua phương thức nào?",
            CHUNKS_HOCPHI,
            "Tiền miễn giảm học phí và hỗ trợ chi phí học tập được Nhà trường chuyển khoản trực tiếp vào số tài khoản ngân hàng của chính sinh viên đã đăng ký và liên kết trên cổng thông tin https://sv.iuh.edu.vn.",
            ["Chuyển khoản trực tiếp vào tài khoản ngân hàng của sinh viên", "Tài khoản phải được liên kết trên cổng sv.iuh.edu.vn"],
            ["tài khoản ngân hàng", "sv.iuh.edu.vn", "miễn giảm"]
        ),
        (
            "Sinh viên rớt môn Giáo dục thể chất có bị hạ bậc xếp loại tốt nghiệp không?",
            "Điểm môn Thể dục có tính vào điểm trung bình tích lũy CPA để xếp hạng bằng tốt nghiệp không ạ?",
            CHUNKS_DIEM,
            "Điểm các học phần Giáo dục thể chất và Giáo dục quốc phòng là học phần điều kiện, được ghi nhận 'Đạt' hoặc 'Không đạt', KHÔNG tính vào điểm trung bình chung tích lũy (CPA) và do đó không làm thay đổi điểm CPA xếp hạng tốt nghiệp (tuy nhiên bắt buộc phải hoàn thành mới được cấp bằng).",
            ["Điểm GDTC không tính vào CPA tích lũy", "Là học phần điều kiện bắt buộc hoàn thành để tốt nghiệp"],
            ["GDTC", "không tính vào CPA", "điều kiện"]
        ),
        (
            "Thủ tục xin chuyển ngành học tại IUH cần nộp hồ sơ ở đâu?",
            "Em muốn làm đơn xin đổi sang ngành học khác thì nộp về phòng ban nào của trường giải quyết?",
            CHUNKS_BAOLUU,
            "Sinh viên làm đơn xin chuyển ngành theo mẫu quy định và nộp về Phòng Đào tạo (Bộ phận Một cửa Nhà E). Điều kiện: Phải hoàn thành năm thứ nhất, không bị cảnh báo học tập và có điểm trúng tuyển bằng hoặc cao hơn điểm chuẩn ngành xin chuyển.",
            ["Nộp đơn chuyển ngành về Phòng Đào tạo (Nhà E)", "Cần thỏa mãn điểm trúng tuyển và không bị cảnh báo học tập"],
            ["chuyển ngành", "Phòng Đào tạo", "Nhà E"]
        ),
        (
            "Mỗi học kỳ chính sinh viên chính quy được đăng ký tối thiểu và tối đa bao nhiêu tín chỉ?",
            "Hạn mức tín chỉ đăng ký học tập trong một học kỳ thông thường tại IUH là từ mấy đến mấy TC?",
            CHUNKS_DKHP,
            "Trong một học kỳ chính, sinh viên xếp loại học lực bình thường được đăng ký tối thiểu là 14 tín chỉ và tối đa không quá 24 tín chỉ; đối với sinh viên học lực yếu hoặc bị cảnh báo học vụ chỉ được đăng ký tối đa 14 tín chỉ.",
            ["Học kỳ chính bình thường: tối thiểu 14 TC, tối đa 24 TC", "Sinh viên bị cảnh báo học tập: đăng ký tối đa 14 TC"],
            ["14", "24", "học kỳ chính"]
        ),
        (
            "Muốn xin giấy xác nhận sinh viên để vay vốn ngân hàng chính sách thì làm thế nào?",
            "Cách làm giấy xác nhận SV vay vốn ngân hàng tại IUH qua mạng có được không bot?",
            CHUNKS_BAOLUU,
            "Sinh viên đăng nhập Cổng thông tin sinh viên https://sv.iuh.edu.vn, vào mục 'Dịch vụ trực tuyến' -> chọn 'Đăng ký giấy xác nhận vay vốn', điền thông tin chi nhánh ngân hàng chính sách xã hội nơi thường trú, sau đó đến nhận bản giấy có đóng dấu mộc tại Phòng CTSV.",
            ["Đăng ký online tại sv.iuh.edu.vn mục Dịch vụ trực tuyến", "Nhận bản giấy có dấu mộc tại Phòng CTSV Nhà E"],
            ["vay vốn", "sv.iuh.edu.vn", "CTSV"]
        ),
        (
            "Khi nào sinh viên IUH bị đình chỉ học tập 1 năm?",
            "Trường hợp nào người học tại ĐH Công nghiệp TP.HCM bị kỷ luật đình chỉ học tập có thời hạn 1 năm?",
            CHUNKS_CANHBAO,
            "Sinh viên bị đình chỉ học tập 01 năm khi: thi hộ hoặc nhờ người khác thi hộ lần thứ nhất, vi phạm kỷ luật thi cử ở mức nghiêm trọng, hoặc đã bị cảnh cáo toàn trường mà tiếp tục tái phạm nội quy trong thời gian thử thách.",
            ["Đình chỉ học tập 1 năm khi nhờ người thi hộ hoặc thi hộ người khác", "Tái phạm nội quy khi đang bị kỷ luật cảnh cáo toàn trường"],
            ["đình chỉ 1 năm", "thi hộ", "kỷ luật"]
        ),
        (
            "Sinh viên IUH sau khi thi lại hoặc học cải thiện điểm thì điểm F ban đầu có bị hủy bỏ hoàn toàn không?",
            "Điểm học phần sau khi học nâng điểm thì có làm biến mất điểm cũ trong học bạ không bot?",
            CHUNKS_DIEM,
            "Theo Quy chế đào tạo tín chỉ IUH, khi sinh viên học cải thiện điểm, cả hai lần học đều xuất hiện trong lịch sử bảng điểm chi tiết, nhưng điểm cao nhất sẽ được hệ thống tự động chọn để tính vào điểm trung bình chung tích lũy (CPA), điểm cũ không bị xóa bỏ.",
            ["Điểm cao nhất sẽ được lấy để tính vào CPA tích lũy", "Lịch sử học tập vẫn ghi nhận cả 2 lần học, điểm F không bị hủy bỏ khỏi hồ sơ"],
            ["điểm cao nhất", "học cải thiện", "CPA"]
        ),
        (
            "Cần đạt điểm IELTS tối thiểu bao nhiêu để được miễn học toàn bộ các học phần tiếng Anh chính khóa tại IUH?",
            "Chứng chỉ IELTS bao nhiêu chấm thì sinh viên được quy đổi đạt chuẩn đầu ra ngoại ngữ ra trường?",
            CHUNKS_TA,
            "Sinh viên đạt chứng chỉ IELTS từ 5.5 trở lên (đối với đại trà) hoặc từ 6.0 trở lên (đối với CLC/TCTA) còn thời hạn 2 năm được miễn toàn bộ các học phần Tiếng Anh trong chương trình đào tạo và được công nhận đạt chuẩn đầu ra ngoại ngữ tốt nghiệp.",
            ["IELTS từ 5.5 trở lên (đại trà) hoặc 6.0 trở lên (CLC) được miễn học phần", "Được công nhận hoàn thành chuẩn đầu ra tiếng Anh tốt nghiệp"],
            ["IELTS", "5.5", "6.0", "chuẩn đầu ra"]
        ),
        (
            "Có được rút bớt học phần sau khi đã đóng tiền học phí không?",
            "Sau khi đóng học phí xong, em có thể làm đơn rút bớt môn học mà không bị điểm F không?",
            CHUNKS_DKHP,
            "Sinh viên được phép rút bớt học phần trong thời hạn 02 tuần đầu của học kỳ chính nếu được sự chấp thuận của cố vấn học tập và Phòng Đào tạo; học phần rút hợp lệ sẽ nhận điểm rút (điểm W), không tính điểm F vào GPA nhưng không được hoàn lại học phí đã nộp.",
            ["Được rút môn trong 2 tuần đầu học kỳ chính", "Nhận điểm W, không tính điểm F nhưng không được hoàn tiền học phí"],
            ["2 tuần đầu", "điểm W", "không hoàn học phí"]
        ),
        (
            "Quy định về việc mang trang phục khi đến trường Đại học Công nghiệp TP.HCM như thế nào?",
            "Nội quy trang phục học đường tại IUH có bắt buộc mặc đồng phục cả tuần không bot?",
            CHUNKS_BAOLUU,
            "Sinh viên khi đến trường phải mặc trang phục lịch sự, chỉnh tề, đi giày hoặc dép có quai hậu; bắt buộc mặc áo đồng phục IUH hoặc áo thể dục theo đúng lịch quy định của khoa và luôn đeo thẻ sinh viên trong suốt thời gian có mặt tại trường.",
            ["Mặc trang phục lịch sự, đi giày hoặc dép có quai hậu", "Mặc đồng phục theo lịch quy định và luôn đeo thẻ sinh viên"],
            ["đồng phục", "thẻ sinh viên", "trang phục"]
        ),
        (
            "Sinh viên muốn tham gia nghiên cứu khoa học sinh viên cấp trường cần liên hệ đơn vị nào?",
            "Để nộp đề tài NCKH sinh viên tại IUH thì liên hệ phòng ban nào hướng dẫn?",
            CHUNKS_BAOLUU,
            "Sinh viên liên hệ trực tiếp Trợ lý Quản lý Khoa học tại Khoa chuyên ngành hoặc Phòng Quản lý Khoa học và Hợp tác Quốc tế (Nhà A) để nhận thông báo, hồ sơ thuyết minh và hướng dẫn đăng ký đề tài NCKH hàng năm.",
            ["Liên hệ Trợ lý Quản lý Khoa học tại Khoa chuyên ngành", "Phòng Quản lý Khoa học và Hợp tác Quốc tế tại Nhà A"],
            ["NCKH", "Phòng Quản lý Khoa học", "Nhà A"]
        )
    ]

    samples = []
    for q1, q2, chunks, ans, facts, numerics in pairs:
        samples.append({
            "subset": "SEMANTIC_CACHE_POSITIVE",
            "question": q1,
            "pair_question_for_cache": q2,
            "expected_cache_hit": True,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": numerics,
        })
    return samples


def get_engine3_negative_cache_samples() -> List[Dict[str, Any]]:
    """Tạo 25 cặp câu hỏi bẫy ngữ nghĩa thực thể (MISS L2 Cache)."""
    traps = [
        (
            "Tân sinh viên Khóa 20 bậc đại học chính quy tại IUH được yêu cầu chuẩn đầu ra tiếng Anh tối thiểu bao nhiêu điểm TOEIC?",
            "Tân sinh viên Khóa 21 bậc đại học chính quy tại IUH được yêu cầu chuẩn đầu ra tiếng Anh tối thiểu bao nhiêu điểm TOEIC?",
            CHUNKS_TA,
            "Khóa 20 (tuyển sinh 2020) áp dụng chuẩn đầu ra TOEIC 450 điểm. Trong khi đó, từ Khóa 21 (tuyển sinh 2021) trở đi, IUH áp dụng chuẩn chứng chỉ tiếng Anh cấp độ B1 (VSTEP Bậc 3 hoặc tương đương), không còn sử dụng mức TOEIC 450 điểm cũ.",
            ["Khóa 20 áp dụng TOEIC 450 điểm", "Khóa 21 áp dụng chuẩn cấp độ B1 (VSTEP Bậc 3)", "Hai khóa áp dụng hai khung chuẩn ngoại ngữ khác nhau"],
            ["450", "B1", "K20", "K21"]
        ),
        (
            "Sinh viên bị cảnh báo kết quả học tập lần 1 thì bị áp dụng biện pháp xử lý gì?",
            "Sinh viên bị cảnh báo kết quả học tập lần 3 liên tiếp thì bị áp dụng biện pháp xử lý gì?",
            CHUNKS_CANHBAO,
            "Cảnh báo học tập lần 1 là mức nhắc nhở học vụ: sinh viên bị giới hạn đăng ký tối đa 14 tín chỉ trong học kỳ kế tiếp. Ngược lại, cảnh báo kết quả học tập lần 3 liên tiếp sẽ dẫn đến quyết định BUỘC THÔI HỌC chính thức từ Hội đồng kỷ luật Nhà trường.",
            ["Cảnh báo lần 1 chỉ giới hạn 14 tín chỉ", "Cảnh báo lần 3 liên tiếp bị buộc thôi học", "Hậu quả pháp lý của hai lần cảnh báo hoàn toàn khác nhau"],
            ["lần 1", "lần 3", "14", "BUOC_THOI_HOC"]
        ),
        (
            "Sinh viên thuộc đối tượng chính sách được giảm 70% học phí theo quy định nào của IUH?",
            "Sinh viên thuộc đối tượng chính sách được giảm 50% học phí theo quy định nào của IUH?",
            CHUNKS_HOCPHI,
            "Mức giảm 70% học phí áp dụng cho sinh viên là người dân tộc thiểu số ở vùng có điều kiện kinh tế - xã hội đặc biệt khó khăn. Trong khi đó, mức giảm 50% học phí áp dụng cho sinh viên là con cán bộ, công nhân viên chức mà cha hoặc mẹ bị tai nạn lao động hoặc bệnh nghề nghiệp hưởng trợ cấp thường xuyên.",
            ["Giảm 70% dành cho người dân tộc thiểu số vùng đặc biệt khó khăn", "Giảm 50% dành cho con cán bộ công nhân bị tai nạn lao động", "Đối tượng thụ hưởng của hai mức hoàn toàn khác nhau"],
            ["70%", "50%", "tai nạn lao động", "dân tộc thiểu số"]
        ),
        (
            "Khối lượng tín chỉ tối đa được phép đăng ký trong một học kỳ chính tại IUH là bao nhiêu?",
            "Khối lượng tín chỉ tối đa được phép đăng ký trong một học kỳ hè tại IUH là bao nhiêu?",
            CHUNKS_DKHP,
            "Trong một học kỳ chính, sinh viên có học lực bình thường được phép đăng ký tối đa 24 tín chỉ. Trong khi đó, ở học kỳ hè (học kỳ phụ), sinh viên chỉ được phép đăng ký tối đa không quá 12 tín chỉ.",
            ["Học kỳ chính cho phép tối đa 24 tín chỉ", "Học kỳ hè chỉ cho phép tối đa 12 tín chỉ", "Giới hạn tải tín chỉ giữa hai kỳ chênh lệch gấp đôi"],
            ["24", "12", "kỳ chính", "kỳ hè"]
        ),
        (
            "Điểm chữ B+ trong thang điểm học phần của IUH được quy đổi sang thang điểm 4 là bao nhiêu?",
            "Điểm chữ C+ trong thang điểm học phần của IUH được quy đổi sang thang điểm 4 là bao nhiêu?",
            CHUNKS_DIEM,
            "Theo Quy chế đào tạo của IUH: Điểm chữ B+ tương ứng với 3.5 điểm trên thang điểm 4 (xếp loại Khá-Giỏi). Trong khi đó, điểm chữ C+ chỉ tương ứng với 2.5 điểm trên thang điểm 4 (xếp loại Trung bình khá).",
            ["Điểm chữ B+ tương đương 3.5 điểm hệ 4", "Điểm chữ C+ tương đương 2.5 điểm hệ 4", "Hai điểm chữ có giá trị quy đổi cách biệt 1.0 điểm"],
            ["3.5", "2.5", "B+", "C+"]
        ),
        (
            "Chương trình đào tạo khối ngành Cử nhân kinh tế tại IUH có tổng số bao nhiêu tín chỉ?",
            "Chương trình đào tạo khối ngành Kỹ sư công nghệ kỹ thuật tại IUH có tổng số bao nhiêu tín chỉ?",
            CHUNKS_CTDT,
            "Chương trình đào tạo cấp bằng Cử nhân (Kinh tế, Luật, Quản trị) gồm khoảng 140 tín chỉ với thời gian đào tạo 3.5 đến 4 năm. Trong khi đó, chương trình cấp bằng Kỹ sư (Công nghệ thông tin, Cơ khí, Điện tử) gồm 150 tín chỉ với thời gian đào tạo 4 đến 4.5 năm.",
            ["Khối Cử nhân gồm khoảng 140 tín chỉ", "Khối Kỹ sư gồm khoảng 150 tín chỉ", "Số lượng tín chỉ và chuẩn cấp bằng khác nhau"],
            ["140", "150", "Cử nhân", "Kỹ sư"]
        ),
        (
            "Sinh viên xin nghỉ học tạm thời (bảo lưu) lần thứ 1 cần đáp ứng điều kiện gì?",
            "Sinh viên xin nghỉ học tạm thời (bảo lưu) lần thứ 3 thì Nhà trường giải quyết như thế nào?",
            CHUNKS_BAOLUU,
            "Sinh viên xin bảo lưu lần thứ 1 được chấp thuận nếu đã học ít nhất 1 học kỳ, CPA >= 2.00 và không bị kỷ luật. Tuy nhiên, quy chế IUH quy định sinh viên không được nghỉ học tạm thời quá 02 lần trong toàn khóa học, vì vậy đơn xin bảo lưu lần thứ 3 chắc chắn BỊ TỪ CHỐI.",
            ["Bảo lưu lần 1 được duyệt nếu đủ điều kiện học tập", "Bảo lưu lần 3 bị từ chối do vượt quá quy định 2 lần toàn khóa", "Quy chế giới hạn tối đa 2 lần nghỉ tạm thời"],
            ["lần 1", "lần 3", "2 lần", "TU_CHOI"]
        ),
        (
            "Sinh viên rút bớt học phần trong 2 tuần đầu của học kỳ thì chính sách học phí thế nào?",
            "Sinh viên hủy học phần sau tuần thứ 4 của học kỳ thì chính sách học phí thế nào?",
            CHUNKS_DKHP,
            "Nếu sinh viên rút bớt học phần hợp lệ trong 2 tuần đầu, học phần được xóa khỏi thời khóa biểu và không bị tính học phí (hoặc chuyển sang kỳ sau). Ngược lại, nếu hủy môn sau tuần thứ 4, sinh viên phải nộp 100% học phí của học phần đó và có thể bị ghi điểm 0 (hoặc điểm F).",
            ["Rút môn trong 2 tuần đầu không mất tiền học phí", "Hủy môn sau tuần thứ 4 mất toàn bộ 100% tiền học phí", "Mốc thời gian thay đổi hoàn toàn trách nhiệm tài chính"],
            ["2 tuần đầu", "tuần thứ 4", "100%", "học phí"]
        ),
        (
            "Hạn chót nộp hồ sơ miễn giảm học phí học kỳ 1 năm học 2025-2026 đối với Khóa 20 là ngày nào?",
            "Hạn chót nộp hồ sơ miễn giảm học phí học kỳ 1 năm học 2025-2026 đối với Khóa 21 là ngày nào?",
            CHUNKS_HOCPHI,
            "Theo Hướng dẫn 05/2025: Đối với sinh viên khóa cũ (như Khóa 20), hạn chót nộp hồ sơ là ngày 31/8/2025. Trong khi đó, đối với tân sinh viên Khóa 21, hạn chót được gia hạn đến ngày 30/9/2025 do lịch nhập học muộn hơn.",
            ["Khóa 20 có hạn chót là ngày 31/8/2025", "Khóa 21 có hạn chót là ngày 30/9/2025", "Hạn nộp của hai khóa chênh lệch 1 tháng"],
            ["31/8/2025", "30/9/2025", "K20", "K21"]
        ),
        (
            "Sinh viên đạt CPA 3.15 và ĐRL 85 thì được xếp loại học bổng khuyến khích loại gì?",
            "Sinh viên đạt CPA 3.25 và ĐRL 85 thì được xếp loại học bổng khuyến khích loại gì?",
            CHUNKS_DIEM,
            "Với CPA 3.15 (< 3.20) và ĐRL 85, sinh viên chỉ đủ điều kiện nhận Học bổng loại Khá. Nhưng với CPA 3.25 (>= 3.20) và ĐRL 85 (>= 80), sinh viên được nâng hạng lên Học bổng loại Giỏi với mức tiền thưởng cao hơn.",
            ["CPA 3.15 chỉ đạt học bổng loại Khá", "CPA 3.25 đạt học bổng loại Giỏi", "Ngưỡng 3.20 là ranh giới quyết định phân hạng"],
            ["3.15", "3.25", "Khá", "Giỏi"]
        ),
        (
            "Môn Kỹ thuật lập trình trong chương trình K20 KHMT có bao nhiêu tín chỉ?",
            "Môn Lập trình Hướng sự kiện .NET trong chương trình K20 KHMT có bao nhiêu tín chỉ?",
            CHUNKS_CTDT,
            "Học phần Kỹ thuật lập trình có thời lượng 3 tín chỉ với cấu trúc 3(2,2,6). Trong khi đó, học phần Lập trình Hướng sự kiện với Công nghệ .NET có thời lượng 4 tín chỉ với cấu trúc 4(3,2,8).",
            ["Kỹ thuật lập trình gồm 3 tín chỉ", "Lập trình .NET gồm 4 tín chỉ", "Hai môn có số tín chỉ và khối lượng thực hành khác nhau"],
            ["3", "4", "Kỹ thuật lập trình", ".NET"]
        ),
        (
            "Sinh viên năm thứ nhất có CPA dưới 1.20 thì bị xử lý học vụ như thế nào?",
            "Sinh viên năm thứ tư có CPA dưới 1.20 thì bị xử lý học vụ như thế nào?",
            CHUNKS_CANHBAO,
            "Sinh viên năm 1 có CPA < 1.20 sẽ nhận Cảnh báo học vụ lần 1. Tuy nhiên, đối với sinh viên năm thứ tư, ngưỡng an toàn tối thiểu là 1.80, do đó CPA < 1.20 là mức vi phạm đặc biệt nghiêm trọng và thường dẫn đến quyết định Buộc thôi học nếu đã từng bị cảnh báo trước đó.",
            ["Năm thứ 1 ngưỡng cảnh báo là 1.20", "Năm thứ 4 ngưỡng yêu cầu tối thiểu là 1.80", "Mức độ xử lý năm 4 nghiêm ngặt hơn năm 1 rất nhiều"],
            ["1.20", "1.80", "Năm 1", "Năm 4"]
        ),
        (
            "Chứng chỉ tiếng Anh TOEIC 450 do IIG cấp có giá trị quy đổi chuẩn đầu ra cho K21 không?",
            "Chứng chỉ tiếng Anh VSTEP B1 do IUH cấp có giá trị quy đổi chuẩn đầu ra cho K21 không?",
            CHUNKS_TA,
            "Không, từ Khóa 21 trở đi IUH không còn áp dụng bảng quy đổi TOEIC 450 điểm cũ để công nhận tốt nghiệp hệ đại học. Ngược lại, chứng chỉ VSTEP B1 (hoặc tương đương) là chuẩn đầu ra bắt buộc và hoàn toàn hợp lệ cho sinh viên Khóa 21.",
            ["TOEIC 450 không còn được chấp nhận chuẩn đầu ra cho K21", "VSTEP B1 là chuẩn đầu ra hợp lệ cho K21", "Hai chứng chỉ có giá trị pháp lý khác nhau đối với K21"],
            ["TOEIC 450", "VSTEP B1", "K21"]
        ),
        (
            "Sinh viên hệ Chuẩn (Đại trà) IUH cần bao nhiêu tín chỉ ngoại ngữ trong chương trình?",
            "Sinh viên hệ Chất lượng cao (CLC) IUH cần bao nhiêu tín chỉ ngoại ngữ trong chương trình?",
            CHUNKS_TA,
            "Hệ Đại trà yêu cầu tích lũy 12 tín chỉ tiếng Anh (gồm Tiếng Anh 1, 2, 3 và chuyên ngành). Trong khi đó, hệ Chất lượng cao yêu cầu khối lượng tiếng Anh tăng cường lên tới 16-20 tín chỉ cùng với các môn cơ sở ngành được giảng dạy bằng tiếng Anh.",
            ["Hệ Đại trà học khoảng 12 tín chỉ tiếng Anh", "Hệ CLC học từ 16 đến 20 tín chỉ ngoại ngữ tăng cường", "Khối lượng đào tạo tiếng Anh giữa 2 hệ khác nhau"],
            ["12", "16", "Đại trà", "Chất lượng cao"]
        ),
        (
            "Học phần thực hành trong phòng thí nghiệm có đơn giá học phí là bao nhiêu tiền 1 tín chỉ?",
            "Học phần lý thuyết thuần túy trên giảng đường có đơn giá học phí là bao nhiêu tiền 1 tín chỉ?",
            CHUNKS_HOCPHI,
            "Đối với chương trình đại trà tại IUH, 1 tín chỉ thực hành trong phòng thí nghiệm/xưởng có đơn giá định mức là 850.000 VNĐ. Trong khi đó, 1 tín chỉ lý thuyết trên giảng đường có đơn giá là 650.000 VNĐ.",
            ["Tín chỉ thực hành có đơn giá 850.000 VNĐ", "Tín chỉ lý thuyết có đơn giá 650.000 VNĐ", "Đơn giá thực hành cao hơn do chi phí thiết bị và hóa chất"],
            ["850.000", "650.000", "thực hành", "lý thuyết"]
        ),
        (
            "Sinh viên đạt điểm thi kết thúc môn là 3.9 điểm hệ 10 thì bị xếp điểm chữ gì?",
            "Sinh viên đạt điểm thi kết thúc môn là 4.0 điểm hệ 10 thì bị xếp điểm chữ gì?",
            CHUNKS_DIEM,
            "Điểm 3.9 hệ 10 nằm trong khoảng < 4.0 nên bị xếp điểm F (0.0 hệ 4 - Không đạt và bắt buộc học lại). Trong khi đó, đạt đúng 4.0 điểm hệ 10 nằm trong khoảng 4.0 - 4.7 nên được xếp điểm D (1.0 hệ 4 - Đạt và qua môn).",
            ["Điểm 3.9 bị điểm F và phải học lại", "Điểm 4.0 đạt điểm D và được công nhận qua môn", "Ranh giới 4.0 phân định giữa Đỗ và Trượt"],
            ["3.9", "4.0", "F", "D"]
        ),
        (
            "Cố vấn học tập có thẩm quyền phê duyệt việc hủy học phần áp cứng không?",
            "Cố vấn học tập có thẩm quyền phê duyệt việc bảo lưu học tập toàn khóa không?",
            CHUNKS_DKHP,
            "Cố vấn học tập có thẩm quyền tư vấn và xác nhận việc điều chỉnh đăng ký/hủy học phần của sinh viên trong kỳ. Tuy nhiên, thẩm quyền phê duyệt đơn bảo lưu kết quả học tập thuộc về Trưởng Phòng Đào tạo và Hiệu trưởng (Ban Giám hiệu), cố vấn học tập không thể tự phê duyệt.",
            ["Cố vấn học tập xác nhận điều chỉnh đăng ký học phần", "Bảo lưu học tập do Ban Giám hiệu/Phòng Đào tạo phê duyệt", "Thẩm quyền giải quyết hai nghiệp vụ hoàn toàn khác nhau"],
            ["Cố vấn học tập", "Ban Giám hiệu", "Phòng Đào tạo"]
        ),
        (
            "Sinh viên khóa 21 nộp hồ sơ miễn giảm học phí vào ngày 05/9/2025 có được chấp nhận không?",
            "Sinh viên khóa 20 nộp hồ sơ miễn giảm học phí vào ngày 05/9/2025 có được chấp nhận không?",
            CHUNKS_HOCPHI,
            "Đối với sinh viên Khóa 21, hạn nộp hồ sơ kéo dài đến ngày 30/9/2025 nên nộp ngày 05/9/2025 là HỢP LỆ. Tuy nhiên, đối với sinh viên Khóa 20, hạn chót là ngày 31/8/2025, vì vậy nộp vào ngày 05/9/2025 đã QUÁ HẠN và bị từ chối.",
            ["Khóa 21 nộp 05/9 là hợp lệ (hạn 30/9)", "Khóa 20 nộp 05/9 bị quá hạn (hạn 31/8)", "Cùng 1 ngày nộp nhưng kết quả đối nghịch giữa 2 khóa"],
            ["05/9/2025", "30/9/2025", "31/8/2025", "HOP_LE", "QUA_HAN"]
        ),
        (
            "Môn Tin học đại cương có bao nhiêu tín chỉ trong khung chương trình?",
            "Môn Cấu trúc dữ liệu và giải thuật có bao nhiêu tín chỉ trong khung chương trình?",
            CHUNKS_CTDT,
            "Môn Nhập môn Tin học (hoặc Tin học đại cương) thường có thời lượng 2 đến 3 tín chỉ. Trong khi đó, môn Cấu trúc dữ liệu và giải thuật là môn cơ sở ngành cốt lõi có thời lượng 4 tín chỉ bao gồm cả lý thuyết và thực hành trên máy.",
            ["Nhập môn Tin học có thời lượng 2-3 tín chỉ", "Cấu trúc dữ liệu có thời lượng 4 tín chỉ", "Khối lượng kiến thức và số tín chỉ khác nhau"],
            ["3", "4", "Tin học đại cương", "Cấu trúc dữ liệu"]
        ),
        (
            "Sinh viên tốt nghiệp loại Xuất sắc có CPA tích lũy từ bao nhiêu điểm trở lên?",
            "Sinh viên tốt nghiệp loại Trung bình có CPA tích lũy từ bao nhiêu điểm trở lên?",
            CHUNKS_DIEM,
            "Tốt nghiệp loại Xuất sắc yêu cầu CPA tích lũy toàn khóa đạt từ 3.60 đến 4.00 (thang 4). Trong khi đó, hạng tốt nghiệp loại Trung bình chỉ yêu cầu CPA trong khoảng từ 2.00 đến 2.49.",
            ["Loại Xuất sắc yêu cầu CPA từ 3.60 đến 4.00", "Loại Trung bình yêu cầu CPA từ 2.00 đến 2.49", "Hai mức xếp hạng tốt nghiệp có khoảng cách điểm rất xa"],
            ["3.60", "2.00", "Xuất sắc", "Trung bình"]
        ),
        (
            "Địa chỉ cổng thông tin đăng ký học phần chính thức của IUH là gì?",
            "Địa chỉ hệ thống học tập trực tuyến (LMS) chính thức của IUH là gì?",
            CHUNKS_DKHP,
            "Cổng thông tin đăng ký học phần và xem thời khóa biểu của sinh viên là http://sv.iuh.edu.vn (hoặc pdt.iuh.edu.vn). Trong khi đó, hệ thống quản lý học tập trực tuyến để nộp bài tập và xem bài giảng là https://lms.iuh.edu.vn.",
            ["Đăng ký học phần trên sv.iuh.edu.vn", "Học trực tuyến trên lms.iuh.edu.vn", "Hai hệ thống đảm nhiệm hai nghiệp vụ học vụ độc lập"],
            ["sv.iuh.edu.vn", "lms.iuh.edu.vn"]
        ),
        (
            "Sinh viên bị điểm D môn Toán cao cấp 1 có được phép học cải thiện để nâng CPA không?",
            "Sinh viên bị điểm B+ môn Toán cao cấp 1 có được phép học cải thiện để nâng CPA không?",
            CHUNKS_DIEM,
            "Theo Quy chế IUH, sinh viên ĐƯỢC PHÉP đăng ký học cải thiện điểm đối với các học phần đạt điểm D hoặc D+ (nhằm nâng điểm tích lũy). Tuy nhiên, học phần đã đạt điểm B+ (điểm Khá-Giỏi) thì KHÔNG ĐƯỢC phép đăng ký học cải thiện.",
            ["Điểm D được phép đăng ký học cải thiện", "Điểm B+ không được phép đăng ký học cải thiện", "Quy chế chỉ cho phép cải thiện đối với điểm thấp"],
            ["D", "B+", "cải thiện", "Quy chế"]
        ),
        (
            "Thời gian đào tạo tối đa bậc Đại học hệ chính quy 4 năm là mấy năm?",
            "Thời gian đào tạo tối đa bậc Đại học hệ liên thông 2 năm là mấy năm?",
            CHUNKS_CTDT,
            "Theo Quy chế IUH: Chương trình đại học chính quy thiết kế 4 năm có thời gian tối đa để hoàn thành là 8 năm (gấp 2 lần thời gian thiết kế). Trong khi đó, hệ liên thông thiết kế 2 năm chỉ có thời gian tối đa là 4 năm.",
            ["Đại học chính quy 4 năm được học tối đa 8 năm", "Liên thông 2 năm được học tối đa 4 năm", "Thời gian tối đa bằng 2 lần thời gian chuẩn"],
            ["8 năm", "4 năm", "tối đa"]
        ),
        (
            "Môn GDQP có cần nộp học phí theo tín chỉ không?",
            "Môn Anh văn tăng cường có cần nộp học phí theo tín chỉ không?",
            CHUNKS_TA,
            "Học phần GDQP&AN thu học phí theo mức quy định khung riêng của Trung tâm Giáo dục Quốc phòng (hoặc trọn gói theo đợt học quân sự). Ngược lại, môn Anh văn tăng cường thu học phí trực tiếp theo đơn giá tín chỉ ngoại ngữ bổ trợ của Nhà trường.",
            ["GDQP thu phí theo quy định khung tập trung", "Anh văn tăng cường thu học phí theo số tín chỉ đăng ký", "Cách thức và mức tính học phí hai môn khác biệt"],
            ["GDQP", "Anh văn tăng cường", "học phí"]
        ),
        (
            "Tân sinh viên K21 có chứng chỉ IELTS 6.5 được miễn học phần Anh văn nào?",
            "Tân sinh viên K21 có chứng chỉ TOEIC 350 được miễn học phần Anh văn nào?",
            CHUNKS_TA,
            "Sinh viên có IELTS 6.5 được miễn thi sát hạch và được công nhận hoàn thành toàn bộ các học phần tiếng Anh chính khóa (Tiếng Anh 1, 2, 3). Trong khi đó, người có TOEIC 350 không đủ chuẩn miễn trừ nào và bắt buộc phải học từ lớp Anh văn tăng cường 1.",
            ["IELTS 6.5 được miễn toàn bộ học phần Tiếng Anh chính khóa", "TOEIC 350 không được miễn và phải học Anh văn tăng cường", "Khoảng cách trình độ dẫn đến lộ trình học tập đối lập"],
            ["6.5", "350", "IELTS", "TOEIC"]
        )
    ]

    samples = []
    for q1, q2, chunks, ans, facts, numerics in traps:
        samples.append({
            "subset": "SEMANTIC_CACHE_NEGATIVE",
            "question": q1,
            "pair_question_for_cache": q2,
            "expected_cache_hit": False,
            "expected_route": "RETRIEVE_AND_GENERATE",
            "ground_truth_chunk_ids": chunks,
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": numerics,
        })
    return samples


if __name__ == "__main__":
    pos = get_engine3_positive_cache_samples()
    neg = get_engine3_negative_cache_samples()
    print(f"Generated Semantic Cache Positive: {len(pos)} pairs")
    print(f"Generated Semantic Cache Negative: {len(neg)} pairs")
    print(f"Total Engine 3 Samples: {len(pos) + len(neg)}")
