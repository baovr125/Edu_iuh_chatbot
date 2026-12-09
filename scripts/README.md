# Scripts

Các script hỗ trợ ở ngoài các service: tải model, kiểm tra nhanh sau triển khai, đánh giá truy xuất, và mã tiền thân của pipeline nạp dữ liệu. **Pipeline nạp tri thức hiện hành** nằm trong chatbot: [services/academic_chatbot_service/app/data_ingestion/](../services/academic_chatbot_service/app/data_ingestion/README.md).

Chạy mọi lệnh từ thư mục gốc repo.

## 1. Script đang dùng

| Script | Mục đích | Cách dùng / ghi chú |
|---|---|---|
| [download_models.py](download_models.py) | Tải hai model ONNX của chatbot (`vietnamese-bi-encoder-onnx`, `bge-reranker-v2-m3-onnx`) từ Hugging Face vào `hf_models/` (không nằm trong git) | `python scripts/download_models.py` (cần `huggingface_hub`; tên repo cấu hình ngay trong script) |
| [deploy_smoke.py](deploy_smoke.py) | Kiểm tra nhanh cổng vào sau khi triển khai bằng `docker-compose.prod.yml`: chỉ gọi GET (health, trang chủ, route đã khóa), không ghi dữ liệu. Tự ký token thử bằng `JWT_SECRET_KEY` đọc từ file env (không in ra) | `python scripts/deploy_smoke.py [--base https://<tên>.ts.net]`; mã thoát 0 nếu mọi ca đạt. Xem [DEPLOY.md](../DEPLOY.md) |
| [security_smoke_test.py](security_smoke_test.py) | Smoke test bảo mật cho stack compose đang chạy (Kong `:8000`): token thiếu/ký bằng khóa cũ đã lộ/hết hạn/không có `exp`/sai issuer, quyền admin (401/403/200), header danh tính giả, `/docs` không lộ, định dạng lỗi chuẩn, CORS; in PASS/FAIL | `python scripts/security_smoke_test.py` (biến `GATEWAY_URL` để đổi địa chỉ). Chỉ gửi yêu cầu không ghi dữ liệu |
| [generate_multi_centroids.py](generate_multi_centroids.py) | Sinh `multi_domain_centroids.npz` (vector tâm theo nhóm chủ đề học vụ) từ các câu mẫu bằng bi-encoder | Ghi vào `services/academic_chatbot_service/app/guardrails/`. **Hiện chưa có đoạn code runtime nào nạp file này** — xem chatbot README |
| [e2e_flashcard/](e2e_flashcard/README.md) | Kiểm chứng đầu-cuối Flashcard/Dashboard qua Kong + Supabase thật và đo giao diện bằng Playwright | Có README riêng |
| [eval/retrieval_eval.py](eval/retrieval_eval.py) | CLI chạy truy xuất hai giai đoạn (RRF + Cross-Encoder rerank) trên **một câu hỏi** để xem ứng viên và điểm | `python scripts/eval/retrieval_eval.py "<câu hỏi>" -k 5 -c 15 [--no-rerank]` (cần `SUPABASE_URL`/`SUPABASE_KEY` trong `.env`) |
| [eval/test_rag_benchmark.py](eval/test_rag_benchmark.py) | Hàm tính **Hit Rate@K, MRR@K, Precision@K** và bộ test của chúng trên một bộ dữ liệu mẫu **viết cứng** trong file | `pytest scripts/eval/test_rag_benchmark.py`; chạy trong job `rag-eval-benchmark` của CI |

> **Lưu ý khi dùng cho báo cáo:** `test_rag_benchmark.py` chỉ kiểm tra tính đúng của công thức đánh giá trên dữ liệu mẫu 4 câu; nó **không** truy vấn hệ thống thật nên **không phải kết quả đánh giá RAG**. Số liệu Hit Rate/MRR của chatbot cần được thu thập riêng (bộ câu hỏi có nhãn tài liệu đúng, chạy qua `retrieval_eval.py` hoặc pipeline thật).

## 2. Mã tiền thân (không thuộc pipeline hiện hành)

| Đường dẫn | Mô tả |
|---|---|
| `visualize_chunks.ipynb`, `visualize_raw_data.ipynb` | Notebook trực quan hóa chunk và dữ liệu thô (đọc `../data/...` của bản pipeline cũ; dữ liệu đó không còn trong repo) |

Hai notebook này **không được gọi** bởi chatbot hay API quản trị; chỉ giữ lại để tham khảo lịch sử.

Mã crawl/chunk đời đầu (`data_pipeline/`, dùng Docling và mô hình embedding `paraphrase-multilingual-MiniLM-L12-v2` khác với schema hiện hành) và `chunk_stats.py` (đọc `data/crawled_markdown/` không còn tồn tại) đã được xóa khỏi repo; xem lịch sử git nếu cần tham khảo.

## 3. Công cụ kiểm thử giao diện

[../tests/e2e/theme_audit/](../tests/e2e/theme_audit/README.md): đo tương phản chữ (WCAG) ở chế độ sáng/tối bằng Chrome thật với API giả.
