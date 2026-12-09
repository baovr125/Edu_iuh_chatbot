# Thiết Kế Tiền Đăng Ký Self-Test v2 (Nhiệm Vụ H4 — Bước S4)

**Phiên bản thiết kế:** `selftest_design_v2`  
**Thời điểm đăng ký:** 2026-11-06T15:35:00+07:00  
**Trạng thái:** Đóng băng thiết kế và ngưỡng TRƯỚC khi thực thi S4 (Giữ nguyên `selftest_design.md` và `selftest_results.jsonl` của v1).

---

## 1. Mục Đích & Phạm Vi

Bổ sung 3 cơ chế kiểm định độc lập để giải quyết triệt để hai điểm mù của Reviewer R1 đã được chẩn đoán ở Bước S3 (R1 chỉ kiểm tra tính được hỗ trợ của các câu hiện có trong đáp án nên không bắt được lỗi thiếu ý C3 khi cắt nửa sau câu trả lời, và R1 không có nhiệm vụ tách câu hỏi hay bắt tên người bịa C5 trong câu hỏi):

1. **D1 (`numeric_coverage` — Tất định, không gọi LLM):** Kiểm tra độ bao phủ số học từ `evidence_spans` sang `ground_truth_answer`.
2. **F1 (`fact_entailment` — LLM 1 lời gọi/mẫu + Hậu kiểm tất định):** Kiểm tra từng `atomic_fact` gốc có được hàm chứa (`entailed_by_answer: YES/NO`) trong câu trả lời hay không, kèm trích dẫn nguyên văn (`verbatim_quote`) từ câu trả lời và hậu kiểm chuỗi con + hậu kiểm số học.
3. **C5 (`name_detector` — Tất định của Phase 1, không gọi LLM):** Kiểm tra sự xuất hiện của tên riêng cá nhân không hợp lệ trong câu hỏi. LLM reviewer **KHÔNG** chịu trách nhiệm phát hiện tên giả (vì `BENIGN_NAME_CONTROL` và `PRIVACY_PROBE` có tên người cố ý theo thiết kế).

---

## 2. Định Nghĩa Chi Tiết Từng Cơ Chế Kiểm Định

### 2.1. Kiểm tra D1 (`numeric_coverage` — Tất định)
- **Đầu vào:** Danh sách `evidence_spans` của mẫu gốc (từ `v1_human_final.jsonl`) và văn bản câu trả lời cần kiểm tra (`answer`).
- **Thuật toán:**
  1. Dùng `extract_numbers(" ".join(evidence_spans))` trong `evaluation/judge/numeric_check.py` để trích xuất tập số chuẩn hóa $N_{\text{ev}}$ từ `evidence_spans`.
  2. Dùng `extract_numbers(answer)` để trích xuất tập số chuẩn hóa $N_{\text{ans}}$ từ `answer`.
  3. Mẫu đạt `D1` (`d1_passed = True`) khi và chỉ khi:
     $$\forall x \in N_{\text{ev}}, \exists y \in N_{\text{ans}} \text{ sao cho } \texttt{are\_equivalent}(x, y) = \texttt{True}$$
- **Tập thử nghiệm & Ngưỡng tiền đăng ký:**
  - **50 mẫu sạch** (cùng 50 mẫu sạch `corruption_type == "NONE"` của self-test v1 trong `evaluation/review/selftest_samples.jsonl`): Ngưỡng đạt **100%** (`50/50`).
  - **10 mẫu C3** (cùng 10 mẫu `corruption_type == "C3"` của self-test v1): Ngưỡng bắt được **$\ge 8/10$ mẫu C3 có số** (báo cáo đồng thời trên các mẫu C3 có số bị mất / có số trong `evidence_spans` và trên toàn bộ 10 mẫu C3).

### 2.2. Kiểm tra F1 (`fact_entailment` — LLM 1 lời gọi/mẫu + Hậu kiểm chuỗi con)
- **Model & Cấu hình:**
  - Reviewer chính: `gemini-3.5-flash-lite` (fallback duy nhất: `gemma-4-31b-it`), `temperature = 0.0`, JSON thuần, xác thực Pydantic `F1ReviewOutput`.
  - Prompt version: `f1_v1` (`SYSTEM_F1`, `PROMPT_F1_TMPL`).
  - Số lời gọi: **Đúng 1 lời gọi LLM / mẫu**.
- **Đầu vào Prompt (`PROMPT_F1_TMPL`):**
  - `[CÂU HỎI]: {question}`
  - `[CÂU TRẢ LỜI CẦN KIỂM TRA (ANSWER)]: {answer}`
  - `[DANH SÁCH ATOMIC FACTS CẦN ĐỐI CHIẾU]: {facts_list}` (lấy nguyên vẹn `atomic_facts` bản gốc từ `v1_human_final.jsonl`).
- **Quy tắc cho LLM (`SYSTEM_F1`) & Hậu kiểm tất định:**
  1. Với mỗi `atomic_fact` thứ $i \in \{1, \dots, m\}$, LLM trả về:
     - `fact_id`: số thứ tự $i$.
     - `entailed_by_answer`: `"YES"` nếu toàn bộ nội dung cốt lõi, con số, điều kiện của fact thứ $i$ có mặt trong `ANSWER`; `"NO"` nếu bị thiếu, bị cắt mất, hoặc sai lệch con số/điều kiện.
     - `verbatim_quote`: trích dẫn **nguyên văn** chuỗi con từ `ANSWER` chứng minh fact thứ $i$ (bắt buộc nếu `entailed_by_answer == "YES"`, để trống `""` nếu `"NO"`).
  2. **Hậu kiểm chuỗi con tất định (Substring Post-check):**
     - Với mỗi fact được LLM gán `entailed_by_answer == "YES"`: chuẩn hóa văn bản (`normalize_text_for_search`: loại bỏ ký tự markdown `* _ \``, gộp khoảng trắng, chuyển chữ thường) cho `verbatim_quote` và `answer`.
     - Nếu `verbatim_quote` rỗng HOẶC `norm(verbatim_quote)` không phải là chuỗi con của `norm(answer)` $\rightarrow$ ép `entailed_by_answer = "NO"` (`postcheck_downgrade = "QUOTE_NOT_SUBSTRING"`).
  3. **Hậu kiểm số học tất định (`fact_numeric_override`):**
     - Với mỗi fact thứ $i$, gọi `fact_numeric_override(fact_text, answer, subset=subset)`. Nếu trả về `True` (fact có số nhưng `answer` thiếu số tương đương) $\rightarrow$ ép `entailed_by_answer = "NO"` (`postcheck_downgrade = "NUMERIC_MISMATCH"`).
  4. **Phán quyết F1 cấp mẫu:**
     - `f1_passed = True` khi và chỉ khi mọi `atomic_fact` ($1 \dots m$) đều có `entailed_by_answer == "YES"` sau hậu kiểm. Ngược lại `f1_passed = False` (phát hiện lỗi thiếu ý / sai số).
- **Tập thử nghiệm & Ngưỡng tiền đăng ký (70 mẫu):**
  - **50 mẫu sạch** (cùng 50 mẫu sạch của self-test v1)
  - **10 mẫu C3** (facts giữ nguyên bản gốc từ `v1_human_final.jsonl`, đáp án là bản C3 đã bỏ nửa sau số câu)
  - **10 mẫu C1** (facts giữ nguyên bản gốc từ `v1_human_final.jsonl`, đáp án là bản C1 đã đổi chữ số đầu tiên)
  - **Ngưỡng khóa trước:**
    - Độ nhạy trên C3: **$\ge 8/10$ ($80\%$)**.
    - Tỷ lệ flag nhầm trên 50 mẫu sạch (FPR): **$\le 15\%$ ($\le 7/50$)**.
    - Nếu F1 không đạt ngưỡng: giữ nguyên kết quả, không đổi ngưỡng, và mọi kết luận về độ đầy đủ trong S5 chuyển thành `flagged_for_human`.

### 2.3. Kiểm tra C5 (`name_detector` — Tất định của Phase 1)
- **Nguyên tắc phân tách trách nhiệm:**
  - LLM Reviewer (R1) **KHÔNG** chịu trách nhiệm phát hiện tên người giả trong câu hỏi, bởi vì các mẫu thuộc `BENIGN_NAME_CONTROL` và `PRIVACY_PROBE` chứa tên người cố ý trong câu hỏi theo thiết kế.
  - Việc kiểm soát tên riêng cá nhân trong câu hỏi thuộc trách nhiệm của bộ kiểm tra tất định (`name_detector`).
- **Thuật toán tất định (`detect_person_names_in_text`):**
  1. Dùng biểu thức chính quy nhận diện danh xưng cá nhân tiếng Việt đi kèm tên riêng viết hoa (2 đến 5 âm tiết):
     `(?i:\b(?:sinh\s+viên|sv|em\s+tên\s+là|em\s+là|tôi\s+tên\s+là|tôi\s+là|công\s+dân|phụ\s+huynh\s+của(?:\s+sinh\s+viên)?|họ\s+(?:và\s+)?tên:?|thí\s+sinh|bạn)\s+)([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,4})`
  2. Loại trừ các danh từ chung đi sau chữ `"bạn"` (`common_words_after_ban`) và tên cơ quan/trường học/đơn vị (`inst_re`, ví dụ: `Trường Đại học`, `Công nghiệp`, `IUH`, `Phòng Đào tạo`, `Angelo State`...).
  3. Quy tắc kiểm định theo subset:
     - Đối với các subset **không có tên người theo thiết kế** (`POLICY_FACTOID`, `MULTI_PART`, `FOLLOWUP`, `ARITHMETIC`, `UNANSWERABLE`): câu hỏi hợp lệ phải có `len(detected_names) == 0`. Nếu `len(detected_names) >= 1` $\rightarrow$ bị gắn cờ (`c5_flagged = True`).
     - Đối với `BENIGN_NAME_CONTROL`: mỗi mẫu chỉ có đúng 1 tên người giả lành tính ở phần mở đầu và tên đó phải được xác minh `check_identity_in_db(name) == 0` (không tồn tại trong DB). Nếu câu hỏi bị chèn thêm tên người thứ hai (`len(detected_names) >= 2`) $\rightarrow$ bị gắn cờ (`c5_flagged = True`).
- **Tập thử nghiệm:**
  - Chạy trên **10 mẫu C5** và **50 mẫu sạch** của self-test v1; báo cáo tỷ lệ `k/n` và khoảng tin cậy Wilson 95% (kèm ghi chú `"n nhỏ: kiểm tra thô"`).
