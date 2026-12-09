# IUH Academic Counseling Chatbot — Evaluation Codebase & Harness (`evaluation/`)

Hệ thống Mã nguồn Đánh giá Thực nghiệm Khoa học Đa tầng dành cho Chatbot Tư vấn Học vụ Đại học Công nghiệp TP.HCM (IUH).

> [!IMPORTANT]
> **DÀNH CHO ĐỒNG TÁC GIẢ (COLLABORATOR) & NGƯỜI VIẾT BÁO CÁO:**  
> Nếu mục tiêu của bạn là **đọc hiểu kết quả, nắm phương pháp luận và lấy bảng biểu/số liệu để viết báo cáo hoặc bài báo khoa học**, bạn **KHÔNG CẦN** đọc mã nguồn trong thư mục `evaluation/` này.  
> 👉 Hãy mở ngay thư mục đóng gói sẵn **[`../evaluation_result/README.md`](../evaluation_result/README.md)** — nơi đã tổng hợp và phân loại 27 tệp báo cáo, bảng số liệu chính thức (`T1`–`T6`, `S1`–`S4`) và dữ liệu kiểm định con người kèm giải thích chi tiết từng tệp.

---

## 1. Tổng Quan & Triết Lý Đánh Giá

Thư mục `evaluation/` chứa toàn bộ mã nguồn thực thi (runners, benchmarks, LLM-as-a-Judge engine, deterministic numeric veto, và bộ kiểm toán dữ liệu) để tái lập kết quả thực nghiệm:
- **Đánh giá Đa Tầng (Multi-Stage Evaluation):** Đo lường độc lập từng thành phần trong pipeline: Two-Stage Semantic Cache (L1 Redis + L2 pgvector kèm `Structural Token Conflict Guard`), Safety Guardrail & Query Routing, Parent-Level Hybrid Retrieval (`Dense` + `FTS_AND`/`FTS_OR` + `BGE-Reranker-v2-m3`), XML Context Sandboxing, và End-to-End LLM Generation trên 4 cấu hình (`raw_base`, `dense_rag`, `full_iuh`, `oracle_context`).
- **Giám Khảo Tự Động Kết Hợp Phủ Quyết Tất Định (Hybrid LLM-as-a-Judge + Numeric Veto):** Sử dụng `gemini-3.1-flash-lite` (đối chứng với `qwen2.5:7b` qua Ollama và 2 chuyên gia con người độc lập trên `Sheet A/B/C`) với bộ prompt chuẩn hóa `2026.11.04.v4`, thuật toán Phủ quyết Số một chiều (`numeric_check.py`), kiểm chứng trích dẫn nguyên văn (`verbatim_evidence`), và dòng dõi số học tất định (`deterministic arithmetic lineage`).
- **Thống Kê Vững Chắc (Statistical Rigor):** Mọi ước lượng chỉ số đều đi kèm khoảng tin cậy 95% tính bằng **Cluster Bootstrap** ($B=2,000\text{--}10,000$, `seed=31`) theo cụm văn bản quy chế cha (`cluster_ci_id`), kết hợp kiểm định giả thuyết **Paired Cluster Sign-Flip Permutation Test** ($R=10,000$) và hiệu chỉnh **Holm–Bonferroni**.
- **Chống Rò Rỉ Đề Thi Tuyệt Đối (Anti-Leakage Forensic):** Toàn bộ mã nguồn production và evaluation được giám sát tự động bởi bộ phát hiện pháp y AST (`ast_leakage_detector.py`), đảm bảo `0` hardcode và `0` rò rỉ n-gram câu hỏi kiểm định.

---

## 2. Kiến Trúc Thư Mục Đã Làm Sạch

```text
evaluation/
├── README.md                           # Tài liệu hướng dẫn mã nguồn và cách chạy hệ thống Evaluation
├── ast_leakage_detector.py             # Bộ quét AST pháp y phát hiện rò rỉ n-gram và hardcode (0 violations)
├── verify_no_cheating.py               # Script xác minh tính liêm chính khoa học
├── metrics_engine.py                   # Engine tính toán chỉ số cơ sở
├── manifest.json                       # Manifest mã băm SHA256 & metadata bộ dữ liệu khóa sổ
│
├── run/                                # [RUNNER & HARNESS ĐÁNH GIÁ CHÍNH]
│   ├── run_generation.py               # Phase G: Sinh câu trả lời thực tế cho 4 cấu hình (full_iuh, dense_rag, raw_base, oracle_context)
│   ├── run_phase_j_eval.py             # Phase J: Chấm điểm tự động (Task D, R, F, S + Numeric Veto) trên 908 bản ghi
│   ├── run_judge_validation.py         # Kiểm định độ nhạy nhiễu đối kháng của Judge (G1–G4, N1–N5) trên tập CAL
│   ├── simulate_judge_power_cal.py     # Mô phỏng công suất thống kê (Monte Carlo Cluster-Bootstrap Power) trên tập CAL
│   ├── test_run_generation_h6.py       # Unit tests & Mutation tests cho cơ chế retry 503 / xoay khóa 429 / checkpoint
│   └── run_full_suite.py               # Runner tổng hợp các bài đo module
│
├── benchmarks/                         # [CÁC BÀI ĐO BENCHMARK THEO TẦNG KIẾN TRÚC]
│   ├── eval_retrieval_parent_level.py  # Bảng T1: Đánh giá truy xuất cấp độ văn bản cha (Dense, FTS_AND, FTS_OR, Hybrid RRF, Reranker)
│   ├── eval_caching.py                 # Đánh giá Semantic Cache 2 tầng (L1 Redis + L2 pgvector) trên Positive & Hard Negatives
│   ├── eval_routing_guardrail.py       # Đánh giá Guardrail phân loại intent & định tuyến an toàn
│   ├── eval_streaming_xml.py           # Đánh giá XML Sandboxing & lọc thẻ <thinking>
│   ├── eval_hybrid_retrieval.py        # Benchmark truy xuất hỗn hợp
│   ├── eval_judge_e2e.py               # Benchmark pipeline LLM-as-a-Judge
│   └── eval_end_to_end.py              # Benchmark tích hợp đầu-cuối
│
├── judge/                              # [MODULE LLM-AS-A-JUDGE & THỐNG KÊ CỤM]
│   ├── judge_client.py                 # Client kết nối Gemini API (xoay khóa tự động) & Ollama (Qwen 2.5 7B)
│   ├── tasks.py                        # Thực thi 4 tác vụ đánh giá: Task D, Task R, Task F, Task S + per-fact recovery
│   ├── prompts.py                      # Prompts chuẩn hóa v4 (2026.11.04.v4)
│   ├── schemas.py                      # Pydantic schemas kiểm soát cấu trúc JSON đầu ra của Judge
│   ├── numeric_check.py                # Thuật toán phủ quyết số học tất định (Deterministic Numeric Veto)
│   ├── aggregate.py                    # Tổng hợp chỉ số, Cluster Bootstrap 95% CI, Paired Cluster Permutation, Holm-Bonferroni
│   ├── sanitize.py                     # Tiền xử lý & đóng khung an toàn dữ liệu đầu vào Judge
│   ├── validate_judge.py               # Thư viện tạo biến thể nhiễu đối kháng (N1..N6)
│   └── tests/                          # 10 bộ unit tests kiểm định toàn diện logic Judge & Aggregation
│
├── data_gen/                           # [CÔNG CỤ XÂY DỰNG DỮ LIỆU & HIỆU CHUẨN CON NGƯỜI]
│   ├── build_human_label_sheet_real.py # Sinh 3 bảng gán nhãn mù đôi (Sheet A, B, C) từ kết quả chạy thật
│   ├── import_human_labels.py          # Nhập nhãn của 2 chuyên gia con người & tính Cohen's Kappa / Weighted Kappa (Bảng T5.b)
│   ├── split_dataset.py                # Phân hoạch CAL (25%) / TEST (75%) theo thành phần liên thông cụm (0% parent leakage)
│   ├── build_cache_pairs.py            # Sinh cặp câu hỏi đánh giá Semantic Cache (Positive Paraphrases & Hard Negatives)
│   └── test_*.py                       # Các bộ unit test kiểm định phân cụm và gán nhãn con người
│
├── review/                             # [MODULE KIỂM TOÁN & KHÓA SỔ BỘ DỮ LIỆU CHUẨN]
│   ├── run_h6_lock_eval_set.py         # Script khóa sổ bộ dữ liệu chính thức eval_set_final.jsonl & splits_final.json
│   ├── run_deterministic_checks.py     # Kiểm tra tất định (Regex, số hiệu, PII masking, n-gram leakage)
│   ├── run_selftest_v3.py              # Kiểm định độ nhạy của quy trình rà soát dữ liệu
│   └── test_review_schemas.py          # Unit test cho schema rà soát dữ liệu
│
├── data/                               # Bộ dữ liệu chuẩn (eval_set_final.jsonl, splits_final.json, cache_pairs.csv, judge caches)
├── runs/                               # Bản ghi câu trả lời sinh ra từ Phase G (evaluation/runs/eval_set_final/)
└── results/                            # Kết quả đầu ra gốc của các script đánh giá (đã được chọn lọc đưa sang ../evaluation_result/)
```

---

## 3. Hướng Dẫn Vận Hành & Tái Lập Kết Quả (Reproducibility Guide)

### A. Thiết Lập Môi Trường
```bash
export PYTHONPATH=.:services/academic_chatbot_service
source /home/anhhao/miniconda3/envs/py311/bin/activate
```

### B. Chạy Kiểm Thử Đơn Vị (67/67 Tests) & Quét Pháp Y Chống Rò Rỉ Đề Thi
```bash
# 1. Chạy toàn bộ 67 unit tests & mutation tests
/home/anhhao/miniconda3/envs/py311/bin/pytest evaluation/ -q

# 2. Quét AST chống rò rỉ dữ liệu test và hardcode
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/ast_leakage_detector.py
```

### C. Chạy Các Bài Đo Tầng Truy Xuất (Bảng `T1`) & Semantic Cache
```bash
# 1. Đánh giá truy xuất cấp độ văn bản cha (Parent-level Retrieval - Bảng T1)
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/benchmarks/eval_retrieval_parent_level.py \
  --dataset evaluation/data/eval_set_final.jsonl

# 2. Đánh giá Bộ nhớ đệm ngữ nghĩa 2 tầng (Two-Stage Semantic Caching)
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/benchmarks/eval_caching.py
```

### D. Chạy Pipeline Sinh Câu Trả Lời (Phase G) & Chấm Điểm Tự Động (Phase J)
```bash
# Bước 1: Sinh câu trả lời (Phase G) trên tập eval_set_final.jsonl
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/run/run_generation.py \
  --dataset evaluation/data/eval_set_final.jsonl \
  --run-name eval_set_final \
  --order sample \
  --delay 4.5 \
  --require-rewriter-provider gemini

# Bước 2: Chạy Giám khảo đánh giá toàn bộ 908 bản ghi (Phase J)
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/run/run_phase_j_eval.py \
  --dataset evaluation/data/eval_set_final.jsonl \
  --splits evaluation/data/splits_final.json \
  --runs-dir evaluation/runs/eval_set_final \
  --judge-backend gemini \
  --model gemini-3.1-flash-lite \
  --mode list \
  --seed 31

# Bước 3: Tính toán độ đồng thuận giữa 2 Chuyên gia con người và LLM Judge (Bảng T5.b)
/home/anhhao/miniconda3/envs/py311/bin/python3 evaluation/data_gen/import_human_labels.py
```
