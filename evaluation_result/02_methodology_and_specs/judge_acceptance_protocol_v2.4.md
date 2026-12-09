# Phụ Lục Giao Thức Judge v2.4 (Amendment cho v2.3): Chuyển Judge Từ Ollama 7B Local Sang API Gemini/Gemma

- **Hiệu lực:** thay phần "Cấu hình Judge cố định" của `judge_acceptance_protocol_v2.3.md` (bản v2.3 được giữ nguyên, lưu thêm tại `evaluation/archive/judge_acceptance_protocol_v2.3_pre_H7.md`).
- **Khóa trước khi chạy:** judge mới CHƯA từng chạy trên bất kỳ dữ liệu nào tại thời điểm viết; SHA-256 + thời điểm ghi trong `preregistration_hashes.txt`.
- **Lý do thay đổi (quyết định của người dùng, không dựa trên kết quả chạy):** `qwen2.5:7b` quá yếu so với độ phức tạp của câu trả lời/ngữ cảnh học vụ (ngữ cảnh 5 parent đo được tới 7.753/8.192 token ở pilot).

## 1. Cấu hình judge mới

| Vai trò | Model | Ghi chú |
|:---|:---|:---|
| **Judge chính** | `gemini-3.1-flash-lite` (API) | Khác model sinh (`gemini-3.5-flash-lite`) |
| **Judge đối chứng** | `gemma-4-31b-it` (API); `gemma-4-27b-it` chỉ dự phòng | Khác họ model với generator; tên `gemma-4-27b-it` KHÔNG XÁC MINH ĐƯỢC cho tới khi gọi thật |
| Prompt | v4 (`2026.11.04.v4`), KHÔNG chỉnh | Gemma không nhận `system_instruction`/JSON mime nên system prompt được nối vào nội dung (cùng văn bản) |
| Chế độ | `mode=list` + `per_fact` recovery, `temperature=0` | `seed` không áp dụng cho API [KHÔNG XÁC MINH ĐƯỢC mức tất định của API] |
| Cache | `evaluation/data/judge_cache_<model>.jsonl` | Khóa cache gồm tên model + prompt + nội dung |

## 2. Quy tắc độc lập judge–generator (chống self-preference bias)
1. Code từ chối khởi tạo judge nếu `judge_model == gemini-3.5-flash-lite` (cờ `allow_generator_model` chỉ dành cho thử nghiệm, KHÔNG dùng cho bảng chính).
2. Judge chính cùng họ Gemini với generator nên còn rủi ro thiên vị còn lại [SUY ĐOÁN, chưa đo]. Biện pháp đối chứng bắt buộc: chạy judge Gemma trên (a) toàn bộ kiểm định CAL; (b) Task R của 150 mục có nhãn người; báo cáo κ judge–judge và κ judge–người cho từng judge (bootstrap theo `cluster_ci_id`).
3. Nếu thứ hạng 4 Config trên TEST khác nhau giữa hai judge: báo cả hai bảng, không chọn judge theo kết quả có lợi.

## 3. Gating và ngưỡng: GIỮ NGUYÊN v2.3
`G1 ≥ 0.95`, `G2 (N1+veto, chỉ fact có số) ≥ 0.90`, `G3 (N2 không veto) ≥ 0.80`, `G4 (N6) ≥ 0.95`, đánh giá trên CAL (n=59, K_ci=30) cho **từng judge riêng**. Judge không đạt → gắn cờ `JUDGE_INVALID_*`, không dùng cho bảng chính. Mô phỏng công suất v2.3 mô tả phép thử chứ không phụ thuộc loại judge nên không chạy lại.

## 4. Độ bền khi gọi API (cùng chuẩn Phase G)
503/timeout: tối đa 5 lần retry (5/10/20/40/60s); 429 phút: chờ ≤90s; 429 ngày: xoay khóa; hết khóa hoặc hết `--max-calls`: dừng có checkpoint (chạy lại cùng lệnh sẽ dùng cache, không gọi lại lời gọi đã xong). Mỗi lời gọi ghi `evaluation/results/_judge_calls_<model>.log` (thời điểm+múi giờ, key_index, model, model_returned, retries, mã lỗi, thông điệp ≤300 ký tự, latency). Không lưu khóa API.

## 5. Ngân sách lời gọi (đếm từ mã)
- Kiểm định CAL mỗi judge: tối thiểu **414** lời gọi (baseline 59, N1 59, N2 18, N3 42, N4 59, N5 59, N6 59, paraphrase 59 [paraphrase cần thêm 59 lời gọi sinh bằng 3.5-flash-lite sau Phase G]) + lời gọi recovery khi judge trả thiếu mục.
- Phase J mỗi judge: tối đa **3.088** lời gọi (T-D 908, T-R 908, T-F ≤636, T-S 636).
- Hạn mức/ngày của `gemini-3.1-flash-lite` và `gemma-4-*` KHÔNG XÁC MINH ĐƯỢC (chỉ biết 500/ngày/khóa cho 3.5-flash-lite). Nếu 500/ngày/khóa: 3 khóa ≈ 1.500/ngày → Phase J ≈ 2–3 ngày [SUY ĐOÁN].
