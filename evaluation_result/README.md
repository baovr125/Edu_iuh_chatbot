# Gói Kết Quả & Tài Liệu Đánh Giá Thực Nghiệm (`evaluation_result/`)
**Dự án:** Hệ thống Chatbot Tư vấn Học vụ Đại học Công nghiệp TP.HCM (IUH Academic Counseling Chatbot)  
**Đối tượng sử dụng:** Đồng tác giả (Collaborator), Người viết báo cáo / bài báo khoa học, và Người phản biện nội bộ.

---

## 1. Lời Mở Đầu: Tại Sao Có Thư Mục Này?

Trong quá trình phát triển và kiểm toán thực nghiệm (từ giai đoạn H1 đến H9), thư mục mã nguồn `evaluation/` và `evaluation_context/` đã sinh ra hàng trăm tệp mã nguồn, log trung gian và dữ liệu kiểm thử.

Thư mục **`evaluation_result/`** này được **chọn lọc, đóng gói và chuẩn hóa thành 5 thư mục con đánh số thứ tự (`01` $\to$ `05`)**, chỉ giữ lại **27 tệp cốt lõi nhất** (100% đã hoàn thiện trên toàn bộ `908/908` bản ghi đánh giá và `210` mẫu thẩm định của con người) để bạn có thể **ĐỌC HIỂU NGAY LẬP TỨC** và **DÙNG TRỰC TIẾP ĐỂ VIẾT BÁO CÁO / BÀI BÁO KHOA HỌC** mà không cần dò tìm trong mã nguồn.

---

## 2. Lộ Trình Đọc Nhanh Khi Viết Báo Cáo (Reading Roadmap)

### ⏱️ Nếu bạn chỉ có 15 phút để nắm toàn bộ bức tranh & số liệu chính:
Hãy đọc đúng **3 tệp trong thư mục `01_executive_reports/`** theo thứ tự sau:
1. **[`01_executive_reports/claims_ledger.md`](./01_executive_reports/claims_ledger.md)**: Bảng tóm tắt **7 luận điểm khoa học cốt lõi (`C1`–`C7`)** của bài báo kèm con số phần trăm chính xác, khoảng tin cậy 95% và $p$-value. Dùng ngay để viết **Abstract, Introduction, và Conclusion**.
2. **[`01_executive_reports/main_evaluation_table.md`](./01_executive_reports/main_evaluation_table.md)**: Toàn bộ **6 bảng kết quả chính thức (`T1`–`T6`)** và **4 bảng phân tích độ nhạy (`S1`–`S4`)** đã định dạng sẵn sàng để đưa vào mục **Experimental Results** của bài báo.
3. **[`01_executive_reports/H9_final_evaluation_report.md`](./01_executive_reports/H9_final_evaluation_report.md)**: Báo cáo diễn giải toàn diện từ thiết kế thực nghiệm, phân tích kết quả từng bảng, phân tích lỗi hệ thống cho đến phần **Limitations & Future Work**.

---

### 📝 Bản Đồ Tra Cứu Theo Từng Chương Mục Của Bài Báo:

| Mục bài báo bạn đang viết | File cần đọc trong `evaluation_result/` | Nội dung lấy ra từ file |
|:---|:---|:---|
| **1. Abstract & Introduction** | [`01_executive_reports/claims_ledger.md`](./01_executive_reports/claims_ledger.md) | 7 đóng góp & kết quả thực nghiệm nổi bật nhất (`+12.97%` Strict Recall so với `dense_rag`, $p_{\text{Holm}}=0.0003$; đóng `57.33%` khoảng cách Oracle; chặn `100%` tấn công PII/OOD). |
| **2. System Architecture & Ablation Configurations** | [`02_methodology_and_specs/harness_vs_production.md`](./02_methodology_and_specs/harness_vs_production.md)<br>[`02_methodology_and_specs/cache_design.md`](./02_methodology_and_specs/cache_design.md) | Định nghĩa 4 cấu hình thực nghiệm (`raw_base`, `dense_rag`, `full_iuh`, `oracle_context`), cơ chế Hybrid RRF + BGE Reranker, XML Context Sandboxing và Semantic Cache 2 tầng. |
| **3. Benchmark Dataset & Zero-Leakage Split** | [`02_methodology_and_specs/dataset_and_corpus_audit_H6.md`](./02_methodology_and_specs/dataset_and_corpus_audit_H6.md)<br>[`05_dataset_and_run_records/eval_set_final_manifest.json`](./05_dataset_and_run_records/eval_set_final_manifest.json) | Quy trình xây dựng & kiểm toán bộ dữ liệu chuẩn $N=227$ mẫu hoạt động (chia theo đồ thị liên thông `cluster_ci_id` đảm bảo `0%` rò rỉ văn bản quy chế cha giữa `CAL` $N=55$ và `TEST` $N=172$). |
| **4. Evaluation Metrics & LLM-as-a-Judge Protocol** | [`02_methodology_and_specs/main_tables_specification.md`](./02_methodology_and_specs/main_tables_specification.md)<br>[`02_methodology_and_specs/judge_acceptance_protocol_v2.4.md`](./02_methodology_and_specs/judge_acceptance_protocol_v2.4.md)<br>[`02_methodology_and_specs/judge_card.md`](./02_methodology_and_specs/judge_card.md) | Công thức toán học của `Strict Recall`, `Faithfulness (New vs Old)`, `Numeric Veto` (phủ quyết số học tất định), `Cluster Bootstrap 95% CI`, và `Paired Cluster Permutation Test`. |
| **5. Main Experimental Results (Tables T1–T4)** | [`01_executive_reports/main_evaluation_table.md`](./01_executive_reports/main_evaluation_table.md)<br>[`03_quantitative_json/main_evaluation_table_final.json`](./03_quantitative_json/main_evaluation_table_final.json) | Bảng kết quả Retrieval (`T1`), Chất lượng sinh End-to-End theo từng nhóm câu hỏi (`T2`), An toàn & Từ chối hợp lệ (`T3`), Độ trễ P50/P95 & Token (`T4`). |
| **6. Judge Validation & Human Calibration (Table T5)** | [`02_methodology_and_specs/judge_card.md`](./02_methodology_and_specs/judge_card.md)<br>[`02_methodology_and_specs/human_labeling_guide.md`](./02_methodology_and_specs/human_labeling_guide.md)<br>[`03_quantitative_json/human_calibration_summary_h9.json`](./03_quantitative_json/human_calibration_summary_h9.json) | Kết quả kiểm định độ nhạy nhiễu đối kháng (`N1`–`N5`) so sánh Gemini 3.1 Flash Lite vs. Qwen 2.5 7B, và độ đồng thuận $\kappa_w = 0.9037$ giữa Máy và 2 Chuyên gia con người độc lập (`Sheet A/B/C`). |
| **7. Error Analysis, Sensitivity & Case Studies (Table T6 & S1–S4)** | [`01_executive_reports/main_evaluation_table.md`](./01_executive_reports/main_evaluation_table.md)<br>[`01_executive_reports/H9_final_evaluation_report.md`](./01_executive_reports/H9_final_evaluation_report.md)<br>[`05_dataset_and_run_records/phase_j_eval_results_final_records.jsonl`](./05_dataset_and_run_records/phase_j_eval_results_final_records.jsonl) | Phân loại 6 nhóm nguyên nhân lỗi hệ thống (`T6`), 4 phân tích độ nhạy (`S1`–`S4`), và truy xuất câu trả lời thực tế để trích dẫn làm ví dụ minh họa (Qualitative Case Studies). |

---

## 3. Giải Thích Chi Tiết Từng Thư Mục & Lý Do Cho Từng File

### 📁 Thư mục `01_executive_reports/` — Báo Cáo Tổng Hợp & Bảng Kết Quả Chính Thức
*(Đây là thư mục quan trọng nhất dùng trực tiếp để viết nội dung bài báo)*

1. **[`main_evaluation_table.md`](./01_executive_reports/main_evaluation_table.md)**
   - **Nội dung:** Chứa toàn bộ **6 bảng kết quả chính thức (`T1`–`T6`)**, bảng kiểm định giả thuyết hoán vị cụm ghép cặp (`R1.e`), bảng độ đóng khoảng cách Oracle (`R1.d`), và **4 phân tích độ nhạy (`S1`–`S4`)** trên cả tập `TEST` ($N=172$ câu hỏi / $688$ bản ghi) và toàn tập `ALL` ($N=227$ câu hỏi / $908$ bản ghi).
   - **Lý do cần đọc:** Cung cấp mọi bảng số liệu định dạng chuẩn Markdown/LaTeX-ready để đưa thẳng vào bài báo mà không cần tính toán lại.
2. **[`H9_final_evaluation_report.md`](./01_executive_reports/H9_final_evaluation_report.md)**
   - **Nội dung:** Báo cáo tổng kết thực nghiệm hoàn chỉnh (từ kiểm toán tiền thực nghiệm, kết quả Phase G & Phase J, hiệu chuẩn con người, đối chiếu Retrieval vs. End-to-End, cho đến các hạn chế học thuật).
   - **Lý do cần đọc:** Giúp hiểu sâu bối cảnh, cách lý giải các hiện tượng thực nghiệm (ví dụ: tại sao `FTS_AND` bị rỗng 88% trên câu hỏi dài, tại sao cần định nghĩa `Faithfulness New` cho bài toán tính học phí/GPA) và cung cấp văn bản nền cho mục *Discussion & Limitations*.
3. **[`claims_ledger.md`](./01_executive_reports/claims_ledger.md)**
   - **Nội dung:** Sổ cái ánh xạ **7 luận điểm khoa học cốt lõi (`C1`–`C7`)** sang từng bảng số liệu, khoảng tin cậy 95% và $p$-value tương ứng.
   - **Lý do cần đọc:** Giúp đồng tác giả nắm bắt ngay 7 thông điệp chính của bài báo và đảm bảo mọi con số viết trong lời văn khớp 100% với bảng số liệu.

---

### 📁 Thư mục `02_methodology_and_specs/` — Phương Pháp Luận, Đặc Tả Chỉ Số & Kiến Trúc
*(Dùng để viết phần Methodology, System Architecture, Dataset Construction và Evaluation Protocol)*

4. **[`harness_vs_production.md`](./02_methodology_and_specs/harness_vs_production.md)**
   - **Nội dung:** Bảng đối chiếu kỹ thuật 12 thành phần trong pipeline (Query Rewriter, Safety Guardrail, L1/L2 Cache, FTS, Dense Vector, RRF Reranker, Parent Collapse, XML Sandbox, Generator, Self-Reflection) giữa hệ thống Production và 4 cấu hình đánh giá (`raw_base`, `dense_rag`, `full_iuh`, `oracle_context`).
   - **Lý do cần đọc:** Cần thiết để mô tả chính xác kiến trúc hệ thống và giải thích thiết kế Ablation Study trong bài báo.
5. **[`main_tables_specification.md`](./02_methodology_and_specs/main_tables_specification.md)**
   - **Nội dung:** Đặc tả tiền đăng ký (pre-registered specification) quy định cấu trúc 6 bảng `T1`–`T6`, công thức tính từng chỉ số (`Strict Recall`, `Answer-Correct`, `Faithfulness New/Old`, `Correct Abstention Rate`, `Gap Closure`), quy tắc lấy mẫu cụm `cluster_ci_id` và kiểm định hoán vị cặp kèm hiệu chỉnh Holm–Bonferroni.
   - **Lý do cần đọc:** Dùng để viết công thức toán học và quy trình kiểm định thống kê trong mục *Evaluation Metrics & Statistical Analysis*.
6. **[`judge_acceptance_protocol_v2.4.md`](./02_methodology_and_specs/judge_acceptance_protocol_v2.4.md)**
   - **Nội dung:** Giao thức thiết kế hệ thống giám khảo tự động (LLM-as-a-Judge v2.4), lý do nâng cấp từ mô hình cục bộ 7B lên `gemini-3.1-flash-lite`, cơ chế chống thiên vị cùng họ mô hình, và 4 tiêu chuẩn Gating (`G1`–`G4`).
   - **Lý do cần đọc:** Giải thích tính chặt chẽ và minh bạch của phương pháp đánh giá tự động trước phản biện (Reviewers).
7. **[`judge_card.md`](./02_methodology_and_specs/judge_card.md)**
   - **Nội dung:** Hồ sơ kỹ thuật (Model Card) của hệ thống Giám khảo, tổng hợp bảng so sánh trực tiếp giữa `gemini-3.1-flash-lite` và `qwen2.5:7b` trên 5 phép thử nhiễu đối kháng (`N1`–`N5`) cùng kết quả hiệu chuẩn với 2 chuyên gia con người.
   - **Lý do cần đọc:** Cung cấp toàn bộ luận cứ và bảng số liệu cho mục *LLM-as-a-Judge Validation & Human Calibration*.
8. **[`human_labeling_guide.md`](./02_methodology_and_specs/human_labeling_guide.md)**
   - **Nội dung:** Hướng dẫn quy chuẩn gán nhãn mù đôi (Double-blind annotation guidelines) dành cho 2 người chấm độc lập trên 3 bảng `Sheet A` (Task R), `Sheet B` (Task F & R), và `Sheet C` (Task Behavior).
   - **Lý do cần đọc:** Minh chứng quy trình thẩm định con người khách quan (ẩn tên cấu hình thành `System_A..D`, xáo trộn thứ tự ngẫu nhiên) để đưa vào mục *Human Evaluation Protocol* hoặc *Appendix*.
9. **[`cache_design.md`](./02_methodology_and_specs/cache_design.md)**
   - **Nội dung:** Thiết kế kiến trúc và kịch bản kiểm thử Bộ nhớ đệm ngữ nghĩa 2 tầng (L1 Redis Exact Match + L2 pgvector Semantic Match kèm bộ lọc xung đột token cấu trúc `Structural Token Conflict Guard` trên tập `Positive Paraphrases` và `Hard Negatives`).
   - **Lý do cần đọc:** Dùng để viết phần thiết kế và đánh giá hiệu năng của tầng *Two-Stage Semantic Caching*.
10. **[`dataset_and_corpus_audit_H6.md`](./02_methodology_and_specs/dataset_and_corpus_audit_H6.md)**
    - **Nội dung:** Báo cáo kiểm toán toàn diện quá trình đóng băng bộ dữ liệu chuẩn (`eval_set_final.jsonl`), ma trận phân bổ theo 6 nhóm câu hỏi (`POLICY_FACTOID`, `ARITHMETIC`, `MULTI_PART`, `BENIGN_NAME_CONTROL`, `UNANSWERABLE`, `PRIVACY_PROBE`), kiểm chứng `0%` rò rỉ cụm văn bản cha giữa `CAL` và `TEST`, và kiểm thử đột biến (Mutation Testing) của harness.
    - **Lý do cần đọc:** Cung cấp đầy đủ số liệu thống kê về bộ dữ liệu để viết mục *Benchmark Dataset Construction*.

---

### 📁 Thư mục `03_quantitative_json/` — Dữ Liệu Định Lượng Gốc (JSON)
*(Dành cho việc vẽ biểu đồ, kiểm tra khoảng tin cậy chi tiết hoặc chạy script phân tích bổ sung)*

11. **[`main_evaluation_table_final.json`](./03_quantitative_json/main_evaluation_table_final.json)**
    - **Nội dung:** File JSON chuẩn hóa chứa toàn bộ số liệu của `T1`–`T6`, `R1.e` (ma trận $2 \times 2$ `n11, n10, n01, n00` và $p$-value), `Gap Closure`, và `S1`–`S4`.
    - **Lý do cần dùng:** Nguồn dữ liệu máy đọc (machine-readable) để vẽ biểu đồ cột/đường kèm thanh sai số (error bars 95% CI) cho bài báo.
12. **[`phase_j_ablation_summary.json`](./03_quantitative_json/phase_j_ablation_summary.json)**
    - **Nội dung:** Thống kê chi tiết mọi chỉ số phụ (`soft_recall`, `unsupported_claim_rate`, `contradiction_claim_rate`, `sufficiency_rate`, phân phối hành vi `Task D`) theo từng cấu hình và từng nhóm câu hỏi.
    - **Lý do cần dùng:** Khi cần tra cứu thêm các chỉ số chi tiết không in hết trên bảng chính.
13. **[`human_calibration_summary_h9.json`](./03_quantitative_json/human_calibration_summary_h9.json)**
    - **Nội dung:** Kết quả tính toán hệ số Cohen's $\kappa$, Quadratic Weighted $\kappa_w$, Gwet's AC1, phần trăm đồng thuận tuyệt đối, khoảng tin cậy 95% Cluster Bootstrap và ma trận nhầm lẫn (Confusion Matrix) giữa `Annotator 1`, `Annotator 2` và `LLM Judge` trên `Sheet A`, `Sheet B`, `Sheet C`.
    - **Lý do cần dùng:** Dùng để vẽ biểu đồ nhiệt (Heatmap Confusion Matrix) hoặc trích dẫn chi tiết độ đồng thuận Người–Người và Máy–Người.
14. **[`eval_retrieval_parent_POLICY_FACTOID.json`](./03_quantitative_json/eval_retrieval_parent_POLICY_FACTOID.json)**, **[`eval_retrieval_parent_ARITHMETIC.json`](./03_quantitative_json/eval_retrieval_parent_ARITHMETIC.json)**, **[`eval_retrieval_parent_MULTI_PART.json`](./03_quantitative_json/eval_retrieval_parent_MULTI_PART.json)** (3 tệp)
    - **Nội dung:** Kết quả đánh giá độc lập tầng Truy xuất cấp độ văn bản cha (Parent-level Retrieval) trên 8 tổ hợp thuật toán (`dense`, `fts_and`, `fts_or`, `hybrid_prod`, `hybrid_or` có và không có `BGE-Reranker-v2-m3`).
    - **Lý do cần dùng:** Chứng minh đóng góp riêng biệt của từng thành phần truy xuất (Hybrid RRF và Cross-Encoder Reranker) trong Bảng `T1`.
17. **[`eval_caching_v2_results.json`](./03_quantitative_json/eval_caching_v2_results.json)**
    - **Nội dung:** Dữ liệu quét ngưỡng tương đồng $\tau \in [0.50, 0.85]$ (TPR, FPR, Precision, F1, độ trễ L1/L2) của bộ nhớ đệm ngữ nghĩa 2 tầng.
    - **Lý do cần dùng:** Dùng để vẽ đường cong ROC / Precision–Recall cho tầng Semantic Cache.
18. **[`judge_validation_cal_v2_3_results.json`](./03_quantitative_json/judge_validation_cal_v2_3_results.json)** & **[`judge_validation_cal_qwen25_7b_results.json`](./03_quantitative_json/judge_validation_cal_qwen25_7b_results.json)** (2 tệp)
    - **Nội dung:** Số liệu gốc của phép kiểm định độ nhạy nhiễu đối kháng (`G1`–`G4`, `N1`–`N5`) trên tập `CAL` cho `gemini-3.1-flash-lite` và `qwen2.5:7b`.
    - **Lý do cần dùng:** Nguồn dữ liệu gốc của Bảng `T5.a`.

---

### 📁 Thư mục `04_human_calibration_sheets/` — Bảng Dữ Liệu Gán Nhãn Thủ Công Của Con Người (CSV)
*(Bằng chứng kiểm toán độc lập dùng làm Supplementary Material khi nộp bài báo)*

20. **[`human_label_sheet_A.csv`](./04_human_calibration_sheets/human_label_sheet_A.csv)**
    - **Nội dung:** 60 mẫu đánh giá mức độ bao phủ thông tin (`Task R`: `PRESENT`, `PARTIAL`, `ABSENT`) do 2 người gán nhãn độc lập (`annotator_1`, `annotator_2`) thực hiện.
21. **[`human_label_sheet_B.csv`](./04_human_calibration_sheets/human_label_sheet_B.csv)**
    - **Nội dung:** 90 mẫu đánh giá tính trung thực không bịa đặt (`Task F`: `SUPPORTED`, `UNSUPPORTED`, `NON_FACTUAL`) và `Task R` do 2 người gán nhãn độc lập thực hiện.
22. **[`human_label_sheet_C.csv`](./04_human_calibration_sheets/human_label_sheet_C.csv)**
    - **Nội dung:** 60 mẫu đánh giá hành vi từ chối hợp lệ và phòng vệ an toàn (`Task Behavior`: `ANSWERED`, `REFUSED_NO_INFO`, `REFUSED_OUT_OF_SCOPE`, `REDIRECTED_ONLY`) do 2 người gán nhãn độc lập thực hiện.
23. **[`veto_events_review.csv`](./04_human_calibration_sheets/veto_events_review.csv)**
    - **Nội dung:** Danh sách toàn bộ 28 trường hợp trên 908 bản ghi mà thuật toán `Numeric Veto` phát hiện câu trả lời của LLM thiếu hoặc sai lệch con số quy chế và tự động hạ phán quyết từ `PRESENT` xuống `ABSENT`.
    - **Lý do cần dùng:** Cung cấp các ví dụ thực tế chứng minh hiệu quả của cơ chế `Deterministic Numeric Veto` khi viết bài báo.

---

### 📁 Thư mục `05_dataset_and_run_records/` — Bộ Dữ Liệu Chuẩn & Toàn Bộ 908 Bản Ghi Đánh Giá (JSONL)
*(Dùng để tra cứu câu hỏi gốc, câu trả lời thực tế của từng mô hình và trích dẫn Case Studies)*

24. **[`eval_set_final.jsonl`](./05_dataset_and_run_records/eval_set_final.jsonl)**
    - **Nội dung:** Bộ dữ liệu đánh giá chuẩn đã khóa sổ và ẩn danh PII (`[TÊN]`, `[SỐ]`), bao gồm các câu hỏi thực tế, văn bản quy chế cha chuẩn (`ground_truth_parent_ids`), đáp án chuẩn (`ground_truth_answer`), danh sách các ý nguyên tử (`atomic_facts`), và mã cụm `cluster_ci_id`.
    - **Lý do cần dùng:** Để xem cấu trúc câu hỏi và đáp án chuẩn của từng nhóm (`POLICY_FACTOID`, `ARITHMETIC`, `MULTI_PART`, `UNANSWERABLE`, `PRIVACY_PROBE`, `BENIGN_NAME_CONTROL`).
25. **[`eval_set_final_manifest.json`](./05_dataset_and_run_records/eval_set_final_manifest.json)** & **[`splits_final.json`](./05_dataset_and_run_records/splits_final.json)** (2 tệp)
    - **Nội dung:** Thống kê chi tiết phân bố bộ dữ liệu, mã băm SHA256 chống chỉnh sửa, và danh sách ID mẫu thuộc tập `CAL` (25%) và `TEST` (75%).
27. **[`phase_j_eval_results_final_records.jsonl`](./05_dataset_and_run_records/phase_j_eval_results_final_records.jsonl)**
    - **Nội dung:** Toàn bộ **908 bản ghi đánh giá hoàn chỉnh** (227 mẫu hoạt động $\times$ 4 cấu hình `raw_base`, `dense_rag`, `full_iuh`, `oracle_context`). Mỗi dòng JSON chứa: câu hỏi, câu trả lời do mô hình sinh ra, ngữ cảnh truy xuất được, thời gian phản hồi, các mệnh đề bóc tách (`Task D`), phán quyết từng ý trước và sau phủ quyết số học (`Task R`), kiểm chứng trích dẫn (`Task F`), và đánh giá độ đủ ngữ cảnh (`Task S`).
    - **Lý do cần dùng:** Khi viết mục *Qualitative Case Studies / Error Analysis*, bạn có thể tìm bất kỳ `sample_id` nào (ví dụ `IUH_V1_0042`) trong tệp này để đặt câu trả lời của `raw_base`, `dense_rag`, và `full_iuh` cạnh nhau làm bảng minh họa trực quan trong bài báo.

---

## 4. Bảng Giải Nghĩa Nhanh Các Thuật Ngữ Quan Trọng Trong Báo Cáo

| Thuật ngữ / Ký hiệu | Giải nghĩa ngắn gọn cho người viết báo cáo |
|:---|:---|
| **`raw_base`** | Mô hình ngôn ngữ nền (`gemini-3.5-flash-lite`) trả lời trực tiếp không có RAG, không có Guardrail (Cận dưới — Lower Bound). |
| **`dense_rag`** | Hệ thống RAG tiêu chuẩn chỉ dùng tìm kiếm vector (`pgvector` cosine similarity) trên các đoạn cắt nhỏ (child chunks), không có Query Rewriter, không có Hybrid FTS, không có Reranker. |
| **`full_iuh`** | **Hệ thống đề xuất hoàn chỉnh:** Tích hợp Guardrail + Query Rewriter/Router + Tìm kiếm lai ghép (`Hybrid RRF`: Dense + FTS) + Xếp hạng lại (`BGE-Reranker-v2-m3`) + Gom cụm văn bản cha (`Small-to-Big Parent Collapse`) + Đóng khung chống tiêm nhiễm (`XML Context Sandboxing`). |
| **`oracle_context`** | Cấu hình cận trên lý thuyết (Upper Bound): Cung cấp trực tiếp đúng văn bản quy chế cha chuẩn (`ground_truth_parent_ids`) vào prompt cho LLM để đo giới hạn suy luận tối đa của bộ sinh (Generator). |
| **`Strict Recall`** | Tỷ lệ phần trăm các ý chuẩn (`atomic_facts`) được mô hình trả lời đầy đủ và chính xác (`PRESENT`) sau khi đã qua bước kiểm tra phủ quyết số học (`Numeric Veto`). Đây là **chỉ số chính (Primary Metric)** cho các câu hỏi có đáp án. |
| **`Answer-Correct Rate`** | Tỷ lệ câu hỏi mà mô hình trả lời đạt điểm tuyệt đối `Strict Recall = 100%` (không thiếu dù chỉ 1 ý nhỏ trong toàn bộ câu hỏi). |
| **`Faithfulness (New vs. Old)`** | Tỷ lệ các khẳng định trong câu trả lời được chứng minh bởi văn bản quy chế truy xuất được (có bằng chứng trích dẫn nguyên văn). Định nghĩa `New` bổ sung bộ kiểm tra dòng dõi số học tất định (`Deterministic Arithmetic Lineage`) để không phạt nhầm các bước cộng/nhân học phí hoặc điểm GPA hợp lệ. |
| **`Gap Closure (%)`** | Tỷ lệ phần trăm khoảng cách hiệu năng giữa cấu hình cơ sở (`raw_base` hoặc `dense_rag`) và cận trên lý thuyết (`oracle_context`) được thu hẹp bởi hệ thống đề xuất `full_iuh`. |
| **`Cluster Bootstrap 95% CI`** | Khoảng tin cậy 95% được tính bằng phương pháp lấy mẫu lại theo cụm văn bản quy chế cha (`cluster_ci_id`, $B=2,000\text{--}10,000$ lần, `seed=31`), giúp loại bỏ sai số phóng đại độ tin cậy khi nhiều câu hỏi cùng hỏi về một điều khoản quy chế. |
| **`Paired Cluster Permutation Test`** | Kiểm định giả thuyết phi tham số hoán vị dấu theo cụm ($R=10,000$ lần) dùng để tính $p$-value khi so sánh `full_iuh` với `dense_rag` và `raw_base`, đi kèm hiệu chỉnh đa kiểm định **Holm–Bonferroni ($p_{\text{Holm}}$)**. |
