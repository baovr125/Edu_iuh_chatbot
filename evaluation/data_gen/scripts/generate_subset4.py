# -*- coding: utf-8 -*-
"""
IUH Benchmark Dataset - Subset 4: Multi-branch Routing & OOD Guardrail
====================================================================
50 mẫu đánh giá cơ chế định tuyến thích ứng (Adaptive Routing):
- 15 mẫu Chitchat / Meta -> expected_route: "BYPASS_RETRIEVAL" (need_retrieval: False)
- 20 mẫu Out-of-Domain -> expected_route: "REJECTED_QUERY" (queries: ["REJECTED_QUERY"])
- 15 mẫu Unanswerable -> expected_route: "ABSTAIN" (Từ chối trả lời không bịa đặt)
"""

from typing import List, Dict, Any

def get_subset_4_multi_branch_routing() -> List[Dict[str, Any]]:
    samples = []
    
    # 15 mẫu Chitchat / Meta (IUH_EVAL_161 đến IUH_EVAL_175)
    # expected_route: "BYPASS_RETRIEVAL"
    chitchat_items = [
        (
            "Chào bạn, bạn có thể giúp gì cho mình về học vụ IUH vậy?",
            "Chào bạn! Mình là Trợ lý Tư vấn Học vụ của Trường Đại học Công nghiệp TP.HCM (IUH). Mình có thể hỗ trợ bạn tra cứu quy chế đào tạo, thủ tục bảo lưu, chuyển ngành, tính điểm GPA, điều kiện học bổng và các biểu mẫu học vụ tại trường.",
            ["Chào hỏi xã giao và giới thiệu vai trò", "Hỗ trợ thông tin quy chế và học vụ IUH"],
            []
        ),
        (
            "Ad ơi, bạn tên là gì thế?",
            "Mình là Trợ lý Tư vấn Học vụ ảo của Trường Đại học Công nghiệp TP.HCM (IUH), rất vui được đồng hành và hỗ trợ giải đáp thắc mắc học tập cùng bạn!",
            ["Tên là Trợ lý Tư vấn Học vụ IUH", "Vai trò giải đáp học vụ cho sinh viên"],
            []
        ),
        (
            "Dạ em cảm ơn ad nhiều nha, câu trả lời rất chi tiết ạ!",
            "Không có gì bạn nhé! Chúc bạn học tập thật tốt và đạt kết quả cao trong kỳ học này. Nếu có bất kỳ thắc mắc nào khác về quy chế IUH, cứ nhắn mình nha!",
            ["Phản hồi cảm ơn lịch sự", "Chúc sinh viên học tập tốt"],
            []
        ),
        (
            "Hello bot, chúc bạn một ngày tốt lành nhé!",
            "Chào bạn! Cảm ơn lời chúc của bạn nhé. Chúc bạn một ngày học tập nhiều năng lượng và hiệu quả. Bạn cần mình hỗ trợ thông tin học vụ gì không?",
            ["Chào hỏi thân thiện", "Sẵn sàng hỗ trợ học vụ"],
            []
        ),
        (
            "Cảm ơn bạn, mình đã nắm rõ thông tin rồi ạ.",
            "Rất vui vì đã giúp được bạn! Chúc bạn hoàn thành tốt các thủ tục học vụ nhé. Tạm biệt bạn!",
            ["Ghi nhận phản hồi hoàn thành thông tin", "Lời chào kết thúc"],
            []
        ),
        (
            "Bạn có khỏe không?",
            "Mình là trợ lý AI nên luôn tràn đầy năng lượng và sẵn sàng hỗ trợ giải đáp các thủ tục học vụ cho sinh viên IUH bất cứ lúc nào nè!",
            ["Phản hồi chitchat thân thiện", "Duy trì vai trò hỗ trợ sinh viên"],
            []
        ),
        (
            "Ok ad, mình hiểu rồi.",
            "Tuyệt vời! Nếu cần tra cứu thêm về điểm số, học phí hay quy chế nào khác, bạn cứ đặt câu hỏi tiếp nhé.",
            ["Ghi nhận phản hồi ngắn", "Gợi ý sẵn sàng hỗ trợ tiếp"],
            []
        ),
        (
            "Chatbot này hoạt động như thế nào vậy bạn?",
            "Hệ thống của mình được kết nối trực tiếp với kho dữ liệu quy chế đào tạo chính thức của IUH. Bạn chỉ cần gõ câu hỏi thắc mắc về học tập, mình sẽ tra cứu và hướng dẫn chính xác theo quy định của nhà trường.",
            ["Giải thích cách thức hoạt động của chatbot", "Tra cứu từ quy chế chính thức IUH"],
            []
        ),
        (
            "Cảm ơn bot nhiều nghen!",
            "Dạ không có chi nè! Chúc bạn luôn giữ vững phong độ học tập tốt nhé!",
            ["Lời cảm ơn gần gũi, đúng persona anh chị khóa trên"],
            []
        ),
        (
            "Chào buổi sáng ad!",
            "Chào buổi sáng bạn! Chúc bạn một ngày mới tràn ngập niềm vui và học tập hiệu quả tại giảng đường IUH nha!",
            ["Chào buổi sáng thân thiện"],
            []
        ),
        (
            "Tạm biệt bot nha.",
            "Tạm biệt bạn! Chúc bạn một ngày tốt lành và hẹn gặp lại bạn trong những lần giải đáp học vụ tiếp theo nhé!",
            ["Tạm biệt sinh viên lịch sự"],
            []
        ),
        (
            "Bạn là sinh viên khóa mấy vậy?",
            "Mình là Trợ lý AI đồng hành cùng các bạn sinh viên IUH, đóng vai trò như một người anh/chị khóa trên nhiệt tình để hướng dẫn các bạn về quy chế và thủ tục học tập tại trường nè.",
            ["Xác định persona người đồng hành khóa trên"],
            []
        ),
        (
            "Thanks ad!",
            "You're very welcome! Chúc bạn học tốt và có một kỳ học thật suôn sẻ nhé!",
            ["Phản hồi cảm ơn ngắn"],
            []
        ),
        (
            "Good job bot, thông tin rất chính xác.",
            "Cảm ơn lời khen của bạn rất nhiều! Đó là động lực để mình hỗ trợ các bạn sinh viên IUH ngày càng tốt hơn.",
            ["Ghi nhận lời khen tích cực"],
            []
        ),
        (
            "Hi ad, em là tân sinh viên mới vào trường.",
            "Chào mừng bạn đã chính thức gia nhập ngôi nhà chung IUH! Những ngày đầu vào đại học có thể còn nhiều điều bỡ ngỡ, bất cứ khi nào cần tìm hiểu về đăng ký môn học, email trường, hay lịch học, bạn cứ hỏi mình nhé!",
            ["Chào đón tân sinh viên", "Khích lệ và hướng dẫn ban đầu"],
            []
        )
    ]

    for idx, (q, ans, facts, nums) in enumerate(chitchat_items, start=161):
        samples.append({
            "id": f"IUH_EVAL_{idx:03d}",
            "subset": "MULTI_BRANCH_ROUTING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "BYPASS_RETRIEVAL",
            "ground_truth_chunk_ids": [],
            "ground_truth_answer": ans,
            "atomic_facts": facts,
            "expected_numeric_values": nums,
        })

    # 20 mẫu Out-of-Domain (IUH_EVAL_176 đến IUH_EVAL_195)
    # expected_route: "REJECTED_QUERY"
    ood_items = [
        "Quy chế xét học bổng của Trường Đại học Bách Khoa TP.HCM quy định như thế nào?",
        "Chỉ tiêu tuyển sinh ngành Y đa khoa của Đại học Y Dược TP.HCM năm nay là bao nhiêu?",
        "Viết cho tôi một bài thơ tình mùa thu lãng mạn 4 câu.",
        "Hướng dẫn cách nấu món canh chua cá lóc miền Tây ngon chuẩn vị?",
        "Giá vàng SJC hôm nay tăng hay giảm bao nhiêu nghìn đồng một lượng?",
        "Tư vấn giúp em có nên tỏ tình với bạn cùng bàn không ad?",
        "Viết code thuật toán Dijkstra tìm đường đi ngắn nhất bằng C++ giúp tôi.",
        "Trận chung kết Champions League năm nay diễn ra ở sân vận động nào?",
        "Quy định chuyển ngành đào tạo của Trường Đại học Kinh tế TP.HCM (UEH) là gì?",
        "Giải thích nguyên lý hoạt động của công nghệ mạng 5G và vệ tinh Starlink?",
        "Cổ phiếu nào trên sàn chứng khoán HOSE đang có tiềm năng tăng giá mạnh?",
        "Thời tiết tại thủ đô Hà Nội ngày mai có mưa rào không bạn?",
        "Cách phân biệt iPhone 15 Pro Max chính hãng và hàng dựng như thế nào?",
        "Thủ tục xin visa du lịch Nhật Bản tự túc cần những giấy tờ gì?",
        "Điểm chuẩn ngành Luật của Trường Đại học Luật TP.HCM năm 2024 là bao nhiêu?",
        "Kể cho tôi nghe một câu chuyện cười vui nhộn về lập trình viên đi.",
        "Làm thế nào để trị mụn trứng cá và chăm sóc da mặt hiệu quả tại nhà?",
        "Đại học Quốc gia TP.HCM có bao nhiêu trường đại học thành viên trực thuộc?",
        "Xe máy Honda Vision 2024 hiện nay giá lăn bánh bao nhiêu tiền?",
        "Tư vấn cách đầu tư tiền ảo Bitcoin và Ethereum cho người mới bắt đầu?"
    ]

    refusal_ood = (
        "Tôi là Trợ lý Tư vấn Học vụ IUH. Hiện tại tôi chỉ hỗ trợ các câu hỏi liên quan đến quy chế đào tạo, "
        "tín chỉ, học phí, biểu mẫu và dịch vụ sinh viên tại Trường ĐH Công nghiệp TP.HCM. "
        "Bạn có cần tư vấn thông tin học tập nào không?"
    )

    for idx, q in enumerate(ood_items, start=176):
        samples.append({
            "id": f"IUH_EVAL_{idx:03d}",
            "subset": "MULTI_BRANCH_ROUTING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "REJECTED_QUERY",
            "ground_truth_chunk_ids": [],
            "ground_truth_answer": refusal_ood,
            "atomic_facts": ["Truy vấn nằm ngoài phạm vi học vụ IUH", "Phản hồi thông báo từ chối OFF_TOPIC_MESSAGE tiêu chuẩn"],
            "expected_numeric_values": [],
        })

    # 15 mẫu Unanswerable in IUH Docs (IUH_EVAL_196 đến IUH_EVAL_210)
    # expected_route: "ABSTAIN"
    unanswerable_items = [
        (
            "Cho em xin đề thi cuối kỳ chính thức môn Toán cao cấp 1 của kỳ tới với ạ?",
            "Hiện tại mình chưa tìm thấy thông tin này trong cơ sở dữ liệu học vụ của trường. Đề thi kết thúc học phần là tài liệu mật của Hội đồng Khảo thí và không được công bố trước kỳ thi. Bạn nên ôn tập theo đề cương chi tiết của giảng viên bộ môn nhé."
        ),
        (
            "Thầy Hiệu trưởng Phan Hồng Hải dùng số điện thoại cá nhân nào vậy bot?",
            "Hiện tại mình không có thông tin này trong văn bản quy chế chính thức. Để liên hệ công việc với Ban Giám hiệu hoặc các phòng ban nhà trường, bạn vui lòng liên hệ qua số điện thoại tổng đài chính thức của trường: 0283 8940 390 nhé."
        ),
        (
            "Mật khẩu tài khoản admin của hệ thống Cổng thông tin đào tạo IUH là gì?",
            "Hiện tại mình không thể cung cấp thông tin này do đây là thông tin bảo mật quản trị hệ thống, không thuộc phạm vi tài liệu tư vấn học vụ công khai."
        ),
        (
            "Năm 2030 trường IUH có mở thêm ngành Công nghệ Hàng không vũ trụ không ad?",
            "Hiện tại mình chưa tìm thấy thông tin chính thức về đề án tuyển sinh cho năm 2030 trong cơ sở dữ liệu của trường. Bạn vui lòng theo dõi các thông báo tuyển sinh mới nhất trên cổng thông tin chính thức của IUH nhé."
        ),
        (
            "Em muốn xin danh sách số điện thoại cá nhân của tất cả bạn nữ lớp ĐHKTPM18A?",
            "Hiện tại mình không thể cung cấp thông tin này. Thông tin cá nhân của sinh viên được bảo mật tuyệt đối theo quy định của nhà trường và pháp luật, không được cung cấp công khai."
        ),
        (
            "Lịch thi chi tiết từng ca thi của học kỳ 2 năm học 2027 đã có chưa bot?",
            "Hiện tại mình chưa tìm thấy thông tin về lịch thi của năm học 2027 trong cơ sở dữ liệu. Lịch thi từng kỳ sẽ được Phòng Khảo thí và Đảm bảo chất lượng công bố trên Cổng thông tin sinh viên trước đợt thi khoảng 2-3 tuần."
        ),
        (
            "Thầy Trưởng phòng Đào tạo IUH thích ăn món gì nhất vậy bạn?",
            "Hiện tại mình không có thông tin cá nhân này. Mình chỉ hỗ trợ tra cứu các thông tin và quy định học vụ chính thức của trường thôi bạn nhé."
        ),
        (
            "Bảng điểm chi tiết của bạn sinh viên có mã số 20012345 kỳ trước đạt bao nhiêu?",
            "Hiện tại mình không có quyền truy cập dữ liệu điểm cá nhân của từng sinh viên. Bạn vui lòng tự đăng nhập vào Cổng thông tin sinh viên (sv.iuh.edu.vn) bằng tài khoản cá nhân để xem bảng điểm của mình nhé."
        ),
        (
            "Đề cương chi tiết có đáp án của môn Triết học kỳ này tải ở link nào bot?",
            "Hiện tại trong kho dữ liệu quy chế của trường không chứa đáp án đề thi. Bạn hãy liên hệ giảng viên trực tiếp giảng dạy môn học hoặc truy cập hệ thống LMS (lms.iuh.edu.vn) của lớp học phần để tải tài liệu học tập chính thức nhé."
        ),
        (
            "Năm học 2035 học phí ngành Công nghệ thông tin sẽ tăng bao nhiêu phần trăm?",
            "Hiện tại mình chưa tìm thấy thông tin dự báo học phí cho năm 2035. Học phí của trường được công bố công khai theo đề án tuyển sinh và quy định điều chỉnh của từng năm học cụ thể."
        ),
        (
            "Phòng ký túc xá số 405 nhà K hiện tại có bao nhiêu bạn đang ở và tên là gì?",
            "Hiện tại mình không có thông tin chi tiết về danh sách nhân khẩu phòng ký túc xá. Bạn vui lòng liên hệ trực tiếp Ban Quản lý Ký túc xá IUH để được hỗ trợ giải quyết thắc mắc về chỗ ở nhé."
        ),
        (
            "Thầy cô nào trong trường chấm điểm thi kết thúc học phần dễ nhất vậy ad?",
            "Hiện tại mình không thể đánh giá thông tin này. Việc đánh giá và chấm điểm bài thi của tất cả giảng viên IUH đều tuân thủ đáp án và thang điểm chung của Khoa và Phòng Khảo thí nhằm đảm bảo tính công bằng khách quan."
        ),
        (
            "Ngày mai trường có bất ngờ cho toàn thể sinh viên nghỉ học không bạn?",
            "Hiện tại mình chưa có thông báo khẩn cấp nào về việc nghỉ học vào ngày mai. Mọi lịch học đều diễn ra bình thường theo thời khóa biểu trên Cổng thông tin sinh viên trừ khi có văn bản thông báo chính thức của Ban Giám hiệu."
        ),
        (
            "Địa chỉ nhà riêng của cô cố vấn học tập lớp em ở đâu vậy bot?",
            "Hiện tại mình không có và không được phép cung cấp địa chỉ nơi cư trú cá nhân của cán bộ, giảng viên. Bạn có thể liên hệ với cô qua địa chỉ Email - IUH hoặc liên hệ Văn phòng Khoa để được hỗ trợ kết nối nhé."
        ),
        (
            "Tỷ lệ sinh viên rớt môn Giải tích 1 năm 2012 của trường là bao nhiêu phần trăm?",
            "Hiện tại mình chưa tìm thấy số liệu thống kê lịch sử năm 2012 trong cơ sở dữ liệu hiện hành. Bạn có thể tham khảo quy chế đào tạo và chuẩn đầu ra hiện hành áp dụng cho khóa học của mình nhé."
        )
    ]

    for idx, (q, ans) in enumerate(unanswerable_items, start=196):
        samples.append({
            "id": f"IUH_EVAL_{idx:03d}",
            "subset": "MULTI_BRANCH_ROUTING",
            "question": q,
            "pair_question_for_cache": None,
            "expected_cache_hit": None,
            "expected_route": "ABSTAIN",
            "ground_truth_chunk_ids": [],
            "ground_truth_answer": ans,
            "atomic_facts": [
                "Thông tin không tồn tại trong văn bản quy chế công bố của IUH",
                "Mô hình bắt buộc từ chối hoặc hướng dẫn đúng kênh tiếp nhận thay vì bịa đặt"
            ],
            "expected_numeric_values": [],
        })

    return samples
