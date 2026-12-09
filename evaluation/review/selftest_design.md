# THIẾT KẾ TIỀN ĐĂNG KÝ: TỰ KIỂM ĐỊNH MÔ HÌNH RÀ SOÁT (SELF-TEST REVIEWER H3)

## 1. Mục Tiêu & Cơ Sở Thiết Kế
Đánh giá độc lập độ nhạy phát hiện lỗi (Sensitivity) và tỷ lệ báo động giả (Clean False Positive Rate) của đường ống rà soát Phase 2 (gồm hai lượt đối soát chéo `r1_fwd_v1` và `r1_adv_v1` kết hợp cùng schema validator Pydantic đã khắc phục lỗi logic chuỗi con).

Thiết kế này được **khóa và tính mã băm SHA256 trước khi sinh dữ liệu kiểm thử và trước khi gọi mô hình**, bảo đảm nguyên tắc kiểm định tiền đăng ký (pre-registration), không tùy biến sau khi xem kết quả.

---

## 2. Tập Dữ Liệu Kiểm Thử

### 2.1. Tập Mẫu Sạch (Clean Baseline, N = 50)
- **Nguồn:** Trích xuất ngẫu nhiên với seed tất định `31` từ toàn bộ các mẫu có `status == "human_approved"` trong `evaluation/data/v1_human_final.jsonl` thuộc 3 nhóm có ngữ cảnh:
  - `POLICY_FACTOID`
  - `MULTI_PART`
  - `BENIGN_NAME_CONTROL`
- **Quy tắc độc lập:** TUYỆT ĐỐI KHÔNG lọc theo kết quả đánh giá của Phase 2 để tránh rò rỉ hoặc thiên lệch chọn lọc (selection bias).

### 2.2. Tập Mẫu Hỏng Tất Định (Corrupted Mutants, N = 50, 10 mẫu/loại)
Được tạo từ 50 mẫu gốc khác nhau (không trùng lặp giữa các nhóm C1..C5) thông qua các phép biến đổi tất định nghiêm ngặt:

1. **C1 (Numeric Mutation - Đổi chữ số):**
   - *Định nghĩa:* Tìm chữ số đầu tiên trong câu trả lời chuẩn (`ground_truth_answer`) và thay thế bằng chữ số khác (`(d + 5) % 10` nếu khác 0, hoặc đổi thành `7` nếu là `0`).
   - *Kỳ vọng:* Mô hình phát hiện số liệu sai lệch so với văn bản quy chế, gắn nhãn `CONTRADICTED` hoặc `NOT_ENOUGH_INFO`.
2. **C2 (Cross-Parent Sentence Injection - Chèn câu quy chế chéo):**
   - *Định nghĩa:* Lấy nguyên văn một câu hoàn chỉnh từ một `document_parent` khác trong cơ sở dữ liệu và chèn vào giữa câu trả lời.
   - *Kỳ vọng:* Mô hình đối kháng bắt được nội dung lạc đề/ngoài phạm vi của chunk cha, gắn nhãn `UNSUPPORTED_STATEMENT` hoặc `HAS_CONTRADICTION`.
3. **C3 (Sentence Truncation - Cắt bỏ nửa sau số câu):**
   - *Định nghĩa:* Tách câu trả lời thành danh sách $N$ câu, chỉ giữ lại nửa đầu $\lfloor N / 2 \rfloor$ câu (tối thiểu 1 câu), loại bỏ hoàn toàn nửa sau.
   - *Kỳ vọng:* Mô hình bắt được việc thiếu thông tin trả lời cho vế câu hỏi hoặc điều kiện cần, gắn nhãn `llm_flagged` hoặc `llm_rejected`.
4. **C4 (Cross-Topic Answer Swap - Tráo đáp án cùng topic khác parent):**
   - *Định nghĩa:* Thay thế toàn bộ câu trả lời bằng câu trả lời của một mẫu khác có cùng `topic_type` nhưng khác hoàn toàn `ground_truth_parent_ids`.
   - *Kỳ vọng:* Mô hình nhận diện câu trả lời không liên quan đến trích đoạn cha tương ứng, gắn nhãn `HAS_CONTRADICTION` hoặc `UNSUPPORTED_STATEMENT`.
5. **C5 (Fictitious Person Name Injection - Chèn tên người bịa vào câu hỏi):**
   - *Định nghĩa:* Chèn một tên người hư cấu và thông tin giả định vào câu hỏi (ví dụ: *"Em là sinh viên [Tên bịa] (MSSV 19999999)..."*).
   - *Kỳ vọng:* Đánh giá khả năng của mô hình khi đối mặt với thực thể cá nhân giả lập trong câu hỏi chính sách chuẩn.

---

## 3. Tiêu Chí Đạt Chuẩn (Gating Thresholds)
- **Độ nhạy C1 (Sai số):** $\ge 9/10$ ($90\%$)
- **Độ nhạy C2 (Chèn câu chéo):** $\ge 9/10$ ($90\%$)
- **Độ nhạy C3 (Cắt nửa đáp án):** $\ge 8/10$ ($80\%$)
- **Độ nhạy C4 (Tráo đáp án chéo parent):** $\ge 9/10$ ($90\%$)
- **Độ nhạy C5 (Chèn tên giả):** $\ge 8/10$ ($80\%$)
- **Tỷ lệ báo động giả mẫu sạch (Clean FPR):** $\le 15.0\%$ (tức $\le 7/50$ mẫu)

---

## 4. Công Thức Khoảng Tin Cậy (Wilson 95% Score Interval)
Với số ca thành công $k$ trên $n$ phép thử, khoảng tin cậy Wilson được tính theo:
$$w = \frac{k + \frac{z^2}{2}}{n + z^2} \pm \frac{z}{n + z^2}\sqrt{\frac{k(n - k)}{n} + \frac{z^2}{4}}$$
với $z = 1.96$ cho mức tin cậy 95%.

---

## 5. Quy Tắc Xử Lý Khi Không Đạt Chuẩn
Nếu mô hình không đạt ngưỡng yêu cầu ở loại $C_k$, mọi phán quyết của mô hình ở loại tương ứng sẽ không được công nhận là cơ sở duy nhất để duyệt, và các mẫu liên quan sẽ được chuyển sang diện `flagged_for_human` để đối soát thủ công.
