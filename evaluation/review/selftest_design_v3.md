# Thiết Kế Tiền Đăng Ký Self-Test v3 — Tác Vụ K1 Kiểm Tra Thiếu Ý (Nhiệm Vụ H5 — Bước T2)

**Phiên bản thiết kế:** `selftest_design_v3`  
**Thời điểm đăng ký:** 2026-11-06T20:28:00+07:00  
**Trạng thái:** Đóng băng thiết kế, prompt, schema và ngưỡng TRƯỚC khi thực thi K1 (Giữ nguyên 100% `selftest_design.md`, `selftest_design_v2.md`, `selftest_results.jsonl`, và `selftest_v2_results.jsonl`).

---

## 1. Mục Đích & Phạm Vi

Chẩn đoán từ Nhiệm vụ H4 cho thấy:
1. Reviewer `R1` chỉ đối chiếu các câu đang có trong `ground_truth_answer` với `passage` nên bỏ lọt lỗi thiếu ý khi câu trả lời bị cắt cụt (như C3).
2. Tác vụ `F1` (`fact_entailment` ở `selftest_design_v2.md`) đạt 9/10 trên C3 và 0/50 FPR trên mẫu sạch, nhưng vì trong dữ liệu thật danh sách `atomic_facts` được sinh cùng lúc từ chính `ground_truth_answer`, nếu bản thân `ground_truth_answer` ban đầu đã bỏ sót một ý bắt buộc trong `passage` đối với `question`, thì `atomic_facts` cũng thiếu ý đó và `F1` không phát hiện được.

Do đó, **Self-Test v3** đăng ký trước **Tác vụ K1 (`completeness`)**: kiểm tra trực tiếp xem `ground_truth_answer` có trả lời **đầy đủ mọi thông tin bắt buộc trong đoạn quy chế gốc (`passage`) cho câu hỏi (`question`)** hay không, **TUYỆT ĐỐI KHÔNG đưa `atomic_facts` hay `evidence_spans` vào đầu vào của LLM**.

---

## 2. Định Nghĩa Tác Vụ K1 (`completeness` — 1 lời gọi LLM/mẫu + Hậu kiểm chuỗi con)

- **Phạm vi subset áp dụng:** `POLICY_FACTOID`, `MULTI_PART`, `ARITHMETIC` (các subset trả lời dựa trên đoạn quy chế gốc có thông tin).
- **Model & Cấu hình:**
  - Reviewer: `gemini-3.5-flash-lite` (`temperature = 0.0`, JSON thuần, xác thực Pydantic `K1ReviewOutput`, không dùng Gemma fallback).
  - Prompt version: `k1_v1` (`SYSTEM_K1`, `PROMPT_K1_TMPL`).
  - Số lời gọi: **Đúng 1 lời gọi LLM / mẫu**.
- **Đầu vào Prompt (`PROMPT_K1_TMPL`):**
  - `[CÂU HỎI]: {question}`
  - `[ĐOẠN QUY CHẾ GỐC (PASSAGE)]: {passage}`
  - `[ĐÁP ÁN CẦN KIỂM TRA (ANSWER)]: {answer}`
  - *(Không truyền `atomic_facts`, không truyền `evidence_spans`).*
- **Cấu trúc Đầu ra (`K1ReviewOutput`) & Quy tắc cho LLM (`SYSTEM_K1`):**
  1. Dựa vào `QUESTION` và `PASSAGE`, LLM xác định danh sách `required_info[]` gồm các mảnh thông tin cốt lõi/bắt buộc trong `PASSAGE` cần phải nêu ra để trả lời trọn vẹn mọi vế/điều kiện trực tiếp của `QUESTION` (không yêu cầu các thông tin phụ ngoài phạm vi câu hỏi).
  2. Mỗi mục trong `required_info[]` (`K1RequiredInfoItem`) gồm:
     - `info_id` (`int`): Số thứ tự $1, 2, \dots$
     - `passage_quote` (`str`): Trích dẫn **NGUYÊN VĂN** chuỗi con từ `PASSAGE` chứa thông tin bắt buộc cần có để trả lời `QUESTION`.
     - `covered_by_answer` (`"YES"` | `"NO"`): `"YES"` nếu thông tin trong `passage_quote` đã được truyền tải đầy đủ và đúng con số/điều kiện trong `ANSWER`; `"NO"` nếu `ANSWER` bỏ sót, cắt cụt, hoặc thiếu ý/vế/con số quan trọng đó.
     - `answer_quote` (`str`): Trích dẫn **NGUYÊN VĂN** chuỗi con từ `ANSWER` thể hiện thông tin đó (bắt buộc nếu `covered_by_answer == "YES"`, để rỗng `""` nếu `"NO"`).
     - `reasoning` (`str`): Giải thích ngắn gọn.
  3. `verdict`: `"COMPLETE"` nếu mọi mục trong `required_info[]` đều có `covered_by_answer == "YES"`; `"INCOMPLETE"` nếu có ít nhất 1 mục `covered_by_answer == "NO"`.
- **Hậu kiểm chuỗi con tất định (Deterministic Substring Post-check):**
  1. Chuẩn hóa văn bản (`normalize_for_substring`: bỏ ký tự định dạng markdown `* _ \` " '`, gộp khoảng trắng, chuyển chữ thường, cắt dấu câu cuối).
  2. Với mỗi mục $i \in \text{required\_info}$:
     - Kiểm tra `passage_quote`: Nếu `norm(passage_quote)` rỗng hoặc **không phải chuỗi con** của `norm(passage)` $\rightarrow$ mục `required_info` đó do LLM tự suy diễn ngoài đoạn gốc (`invalid_passage_quote = True`), bị loại khỏi danh sách yêu cầu bắt buộc.
     - Kiểm tra `answer_quote` (với các mục có `passage_quote` hợp lệ và LLM gán `covered_by_answer == "YES"`): Nếu `norm(answer_quote)` rỗng hoặc **không phải chuỗi con** của `norm(answer)` $\rightarrow$ hạ cấp `covered_by_answer = "NO"` (`downgrade_reason = "ANSWER_QUOTE_NOT_SUBSTRING"`).
  3. **Phán quyết K1 sau hậu kiểm:**
     - Nếu có ít nhất 1 mục `required_info` hợp lệ có `final_covered == "NO"` $\rightarrow$ `k1_verdict = "INCOMPLETE"` (`k1_passed = False`).
     - Ngược lại $\rightarrow$ `k1_verdict = "COMPLETE"` (`k1_passed = True`).

---

## 3. Tập Thử Nghiệm Self-Test v3 & Ngưỡng Tiền Đăng Ký (70 mẫu)

1. **50 mẫu sạch (`NONE`):** Chọn ngẫu nhiên phân tầng (`seed = 31`) từ các mẫu `approved_both` + `llm_approved_only` thuộc 3 subset mục tiêu (`POLICY_FACTOID`, `MULTI_PART`, `ARITHMETIC`).
2. **10 mẫu `C3` (Bỏ nửa sau số câu của đáp án):** Lấy từ các mẫu sạch có đáp án $\ge 2$ câu (`seed = 31`), cắt bỏ $\lfloor n_{\text{sents}} / 2 \rfloor$ câu ở nửa sau (giữ nguyên $\lceil n_{\text{sents}} / 2 \rceil$ câu đầu).
3. **10 mẫu `C6` (Bỏ một câu giữa của đáp án):** Lấy từ các mẫu sạch có đáp án $\ge 3$ câu (`seed = 31`), loại bỏ đúng 1 câu ở vị trí giữa ($\lfloor n_{\text{sents}} / 2 \rfloor$), giữ nguyên câu đầu và câu cuối.

### Ngưỡng Đạt Khóa Trước (Pre-registered Gating Thresholds):
- **Độ nhạy trên `C3`:** Bắt được (`INCOMPLETE`) **$\ge 8/10$ ($80.0\%$)**.
- **Độ nhạy trên `C6`:** Bắt được (`INCOMPLETE`) **$\ge 8/10$ ($80.0\%$)**.
- **Tỷ lệ báo động giả trên 50 mẫu sạch (Clean FPR):** Gắn `INCOMPLETE` nhầm **$\le 15.0\%$ ($\le 7/50$)**.
- Báo cáo đầy đủ tỷ lệ `k/n` và khoảng tin cậy **Wilson 95%** (kèm ghi chú `"n nhỏ: kiểm tra thô"` cho $n=10$).
- **Quy tắc quyết định khóa trước:**
  - Nếu `K1` đạt cả 3 ngưỡng trên: `K1` được dùng làm cổng kiểm định chính thức; mọi mẫu `INCOMPLETE` trong `v1c` và các mẫu factoid mới (T3) chuyển thành `flagged_for_human`.
  - Nếu `K1` không đạt ngưỡng: giữ nguyên kết quả, **không sửa ngưỡng**, `K1` chỉ được ghi nhận làm cờ gợi ý (advisory flag) chứ không tự động loại/hạ cấp mẫu.
