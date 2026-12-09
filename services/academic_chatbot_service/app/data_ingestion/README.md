# Pipeline nạp tri thức (Data Ingestion)

Pipeline biến các trang web và tài liệu của IUH thành **kho tri thức dạng vector** mà [chatbot](../../README.md) truy xuất khi trả lời. Có hai cách chạy dùng chung một bộ thành phần:

1. **CLI** — [run_pipeline.py](run_pipeline.py), chạy từng bước hoặc toàn bộ (nạp hàng loạt, dựng lại từ đầu).
2. **API quản trị** — [../routers/admin_ingest.py](../routers/admin_ingest.py), cho trang `/admin` của frontend: tải file, nhập URL, quét toàn bộ website; theo dõi tiến độ bằng SSE.

## 1. Sơ đồ tổng quát

```mermaid
flowchart TD
    subgraph Nguon["Nguồn dữ liệu"]
        SM["Sitemap<br/>camnang.iuh.edu.vn/sitemap.xml"]
        CAT["Trang danh mục<br/>iuh.edu.vn/vi/thong-bao.html (≤10 trang)"]
        BFS["BFS theo độ sâu<br/>iuh.edu.vn (2), camnang (5), ctsv (4), csm (3)"]
        FIX["URL cố định<br/>tuyensinh.iuh.edu.vn/..."]
        UP["File tải lên (admin)<br/>.pdf / .md / .txt"]
        URLS["URL do admin nhập"]
    end

    SM & CAT & BFS & FIX --> EXT["Bước 0 — URLExtractor<br/>collect_iuh_urls()"]
    EXT --> CRAWL
    URLS --> CRAWL["Bước 1 — ContentCrawler<br/>requests + BeautifulSoup + trafilatura<br/>(đa luồng, so hash để bỏ qua trang không đổi)"]
    CRAWL -->|"PDF đính kèm"| PDF["PDFExtractor<br/>PyMuPDF; nếu gần như không có chữ → OCR"]
    UP --> PDF
    PDF -->|"trang scan"| OCR["ocr_service<br/>Gemini (đổi model khi hết quota)<br/>dự phòng: Tesseract (vie)"]
    CRAWL --> MD[("staging_markdown/*.md<br/>YAML frontmatter + Markdown")]
    PDF --> MD
    MD --> CLEAN["clean_noise()<br/>chuẩn hóa văn bản"]
    CLEAN --> CHUNK["Bước 2 — HybridChunker<br/>Parent (theo heading, ≤1200 token)<br/>→ Child (≤600 ký tự, overlap 100)"]
    CHUNK --> DEDUP["Khử trùng lặp child<br/>MD5 của văn bản đã chuẩn hóa"]
    DEDUP --> JSON[("parents.json / children.json")]
    JSON --> EMB["Bước 3 — SupabaseEmbedder<br/>vietnamese-bi-encoder (768d)"]
    EMB --> DB[("Supabase<br/>documents · document_parents · document_chunks")]
```

## 2. Cấu trúc thư mục

```text
app/data_ingestion/
├── run_pipeline.py            # CLI: --step {all,extract,crawl,chunk,embed,reset}, --reset-db, --clean-local
├── sources.py                 # danh sách nguồn + collect_iuh_urls()
├── extractors/url_extractor.py     # URLExtractor: sitemap / category / BFS
├── crawlers/
│   ├── content_crawler.py     # ContentCrawler: tải trang, ghi Markdown + frontmatter, so hash
│   ├── html_utils.py          # ngày đăng, làm sạch boilerplate, trafilatura → Markdown, lấy link PDF
│   ├── pdf_extractor.py       # PDFExtractor: trích văn bản PDF, kích hoạt OCR khi là bản scan
│   └── ocr_service.py         # execute_ocr(): Gemini với danh sách model xoay vòng
├── chunkers/hybrid_chunker.py # HybridChunker: Parent–Child, bảng, cửa sổ trượt
├── embedders/supabase_embedder.py  # SupabaseEmbedder: embed + ghi 3 bảng
├── utils/                     # logger, text_cleaner (clean_noise), url_helpers (lọc domain)
└── requirements.txt           # phụ thuộc riêng khi chạy CLI độc lập
```

Dữ liệu trung gian nằm ở `data/ingestion/` của repo (mount vào container tại `/app/app/data_ingestion/data`): `urls.json`, `web_structure_graph.json`, `staging_markdown/`, `children.json`, `parents.json`, `mock_supabase_state.json` (bản đồ URL → hash nội dung dùng để bỏ qua trang không đổi; tên có chữ "mock" nhưng đây là file trạng thái thật của crawler).

## 3. Chi tiết từng bước

### 3.1. Bước 0 — Trích xuất URL (`URLExtractor`, `sources.py`)

- **Mục đích:** gom danh sách URL cần cào từ nhiều nguồn khác nhau.
- **Cách làm** (`collect_iuh_urls`): hợp nhất bốn nguồn — sitemap XML; trang danh mục có phân trang (`extract_from_category`); duyệt **BFS** với độ sâu giới hạn cho từng tên miền (`extract_from_bfs`, có `sleep` ngẫu nhiên giữa các request); và danh sách URL tuyển sinh cố định.
- **Lọc:** `url_helpers.clean_and_verify_url` chỉ giữ domain thuộc `iuh.edu.vn`, `camnang`, `tuyensinh`, `ctsv`, `csm`; bỏ mạng xã hội; sửa lỗi sitemap nối dính hai URL.
- **Đầu ra:** `urls.json`, `web_structure_graph.json` (nhóm URL theo domain).

### 3.2. Bước 1 — Cào nội dung (`ContentCrawler`)

- Tải từng trang bằng `requests` (timeout 10 s), phân tích bằng BeautifulSoup để lấy `title`, `breadcrumbs` (thẻ `<ol>`), ngày đăng; loại boilerplate rồi chuyển thành Markdown bằng **trafilatura** (`output_format="markdown"`, giữ link).
- Mỗi PDF được trang dẫn tới sẽ được `PDFExtractor` đọc và nối vào nội dung dưới dòng `--- NỘI DUNG FILE PDF (...) ---`.
- Chạy đa luồng (`ThreadPoolExecutor`, mặc định 5 worker, nghỉ 0,5 s mỗi URL).
- **Cập nhật gia tăng:** hash MD5 của nội dung được so với `mock_supabase_state.json`; không đổi và file `.md` còn tồn tại thì bỏ qua. Nếu nội dung chứa dấu hiệu lỗi OCR của API thì file vẫn được lưu nhưng **không** cập nhật hash để lần sau thử lại.
- **Đầu ra:** mỗi trang một file Markdown với frontmatter YAML gồm `source_url`, `title`, `published_date`, `breadcrumbs`.

### 3.3. PDF và OCR (`PDFExtractor`, `ocr_service`)

1. Đọc văn bản bằng **PyMuPDF** (`page.get_text()`); lưu bản gốc vào `pdfs/`.
2. Nếu văn bản sau `strip()` ngắn hơn 50 ký tự, coi là **bản scan** và chạy OCR từng trang: render pixmap 150 DPI, gửi lên **Gemini** với prompt yêu cầu chép nguyên văn tiếng Việt, giữ cấu trúc bảng. Tối đa 30 trang mỗi file.
3. `execute_ocr` thử lần lượt danh sách model (`OCR_GEMINI_MODELS`); model hết quota (429) bị loại khỏi danh sách trong lúc chạy, lỗi 503 thì chờ 10 giây. Khi tất cả model thất bại, **Tesseract** (`lang='vie'`) được dùng làm phương án cứu hộ nếu đã cài `pytesseract`.
4. Ảnh nhúng trong trang web **không** được OCR (`extract_image_text` cố ý trả chuỗi rỗng); OCR chỉ áp dụng cho PDF.

### 3.4. Bước 2 — Chunking (`HybridChunker`)

Mô hình **Parent–Child (Small-to-Big)**: child nhỏ để tìm kiếm chính xác, parent lớn để đưa cho LLM đọc đủ ngữ cảnh.

```mermaid
flowchart TD
    A["Markdown + frontmatter"] --> B["clean_noise: NFKC, bỏ ký tự ẩn,<br/>nối dòng bị ngắt cứng, xóa (cid:..)"]
    B --> C["Tách theo heading # … ######<br/>→ section + chuỗi header cha"]
    C --> D{"section ≤ 1200 token?"}
    D -- Có --> P["Parent = nguyên section"]
    D -- Không --> E{"có heading phụ in đậm<br/>(số La Mã / số thứ tự)?"}
    E -- Có --> F["Tách theo heading phụ<br/>(nếu vẫn dài → tách theo đoạn)"]
    E -- Không --> G["Tách theo đoạn văn (dòng trống)<br/>(đoạn quá dài → tách theo dòng → theo từ)"]
    F --> P
    G --> P
    P --> H{"parent là bảng Markdown?"}
    H -- Có --> T["split_table: gom các hàng thành khối ≤600 ký tự,<br/>lặp lại hàng tiêu đề ở mỗi khối"]
    H -- Không --> W["split_text_window: đệ quy theo<br/>đoạn → dòng → câu → từ → ký tự,<br/>overlap 100 ký tự"]
    T --> CH["Child: tiền tố [header_path] + nội dung"]
    W --> CH
```

- Tham số mặc định dùng ở cả CLI và API: `max_child_size=600` ký tự, `overlap=100`, `max_parent_tokens=1200`.
- Số token được **ước lượng**: `max(số từ, số ký tự // 4)` (không dùng tokenizer thật).
- `parent_id` và `chunk_id` là MD5 của (`source_url` + phần đầu nội dung + ngữ cảnh), nên ổn định giữa các lần chạy.
- Child được gắn tiền tố là đường dẫn heading để vector chứa ngữ cảnh mục.
- **Khử trùng lặp:** sau khi chunk, child có văn bản (chuẩn hóa chữ thường, gộp khoảng trắng) trùng MD5 chỉ giữ một.

### 3.5. Bước 3 — Embedding và ghi DB (`SupabaseEmbedder`)

- **Mô hình:** `bkai-foundation-models/vietnamese-bi-encoder` (768 chiều). Khi chạy qua API admin, tái sử dụng chính instance (ONNX nếu có) đã nạp sẵn trong chatbot (`get_embedder()`), không nạp thêm model.
- **Văn bản được embed** là `injected_content` = `[Đường dẫn: <breadcrumbs> | Mục: <headers>] ` + nội dung child (hàm `inject_meta`); cột `content` giữ nội dung gốc.
- **Với mỗi tài liệu** (nhóm theo `source_url`):
  1. `upsert` vào `documents` (`on_conflict=source_url`) kèm `content_hash` và `chunk_count`.
  2. **Xóa** `document_parents` và `document_chunks` cũ của tài liệu đó (cập nhật = thay mới).
  3. Chèn `document_parents` theo lô 25, lập bản đồ `parent_id` cục bộ (MD5) → UUID trong DB.
  4. Embed toàn bộ child của tài liệu, chèn `document_chunks` theo lô 25 (tránh HTTP WriteTimeout) kèm `parent_id` thật.
- Mọi lời gọi Supabase đi qua `execute_with_retry` (tối đa 3 lần).
- Cột `fts_tokens` do DB tự sinh từ `injected_content` ([db/README.md](../../../../db/README.md)).

## 4. API quản trị (`/api/admin/ingest`)

Tất cả yêu cầu JWT với `role=admin` (`get_current_admin_user`), đi qua route `admin-routes` của Kong. Chỉ chạy **một tiến trình nạp tại một thời điểm**: nếu trạng thái không phải `idle`/`completed`/`error` thì trả HTTP 400.

| Method | Path | Mô tả |
|---|---|---|
| POST | `/files` | Tải lên `multipart` một hoặc nhiều file `.pdf`, `.md`, `.txt` (định dạng khác bị bỏ qua). Xóa staging cũ, trích xuất, rồi chạy chunk + embed. |
| POST | `/urls` | Body `{"urls": [...]}`: cào đúng các URL đó rồi chunk + embed. |
| POST | `/extract-and-crawl` | Body `{"extra_urls": [...]}`: chạy `collect_iuh_urls` (sitemap/danh mục/BFS) cộng thêm URL, cào, chunk, embed. |
| GET | `/status` | **SSE** phát `{status, message, progress}` mỗi khi đổi trạng thái; kết thúc khi `completed`/`error`. |
| GET | `/documents` | Danh sách tài liệu, phân trang (`page`, `limit ≤ 100`), `sort` (`asc|desc`), `sort_by` (`updated_at|chunk_count`), `search`. |
| PATCH | `/documents/{doc_id}` | Đổi `title`. |
| DELETE | `/documents/{doc_id}` | Xóa chunk rồi xóa tài liệu. |

Các trạng thái: `idle → starting → (parsing | extracting | crawling) → chunking → embedding → completed | error`. Trạng thái nằm **trong bộ nhớ tiến trình** (`ingestion_status`), nên mất khi khởi động lại và không dùng chung giữa nhiều replica.

Lưu ý: luồng API xử lý lại **toàn bộ** `staging_markdown/` mỗi lần chạy chunk (không chỉ file mới), và xóa staging trước mỗi lần nhận file/URL mới.

## 5. Chạy bằng CLI

Chạy từ thư mục `services/academic_chatbot_service` (các import dùng tiền tố `app.`; đã đặt `.env` ở gốc repo với `SUPABASE_URL`, khóa Supabase và `GEMINI_API_KEY`):

```bash
cd services/academic_chatbot_service
pip install -r app/data_ingestion/requirements.txt   # hoặc requirements.txt của service

python -m app.data_ingestion.run_pipeline --step all       # extract → crawl → chunk → embed
python -m app.data_ingestion.run_pipeline --step extract   # chỉ tạo urls.json
python -m app.data_ingestion.run_pipeline --step crawl     # cần urls.json
python -m app.data_ingestion.run_pipeline --step chunk     # cần staging_markdown/
python -m app.data_ingestion.run_pipeline --step embed     # cần children.json (+ parents.json)
python -m app.data_ingestion.run_pipeline --step reset     # XÓA documents, document_parents, document_chunks, semantic_cache
```

Cờ phụ: `--reset-db` (xóa dữ liệu DB trước khi chạy), `--clean-local` (xóa `staging_markdown/`, `children.json`, `parents.json`, `mock_supabase_state.json`). Hai thao tác này **phá dữ liệu**, chỉ dùng khi muốn nạp lại từ đầu.

Sau khi nạp lại kho tri thức, nên xóa semantic cache của chatbot (`DELETE /api/chat/messages/cache`, quyền admin) để câu trả lời cũ không còn được phục vụ.

Mã tiền thân của pipeline này (`scripts/data_pipeline/`, dùng Docling và một mô hình embedding khác) đã được xóa khỏi repo; xem lịch sử git và [scripts/README.md](../../../../scripts/README.md).

## 6. Biến môi trường

| Biến | Dùng bởi | Ý nghĩa |
|---|---|---|
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` / `SUPABASE_KEY` | embedder, admin API | Truy cập DB |
| `GEMINI_API_KEY` | `ocr_service` | OCR PDF scan; thiếu thì `execute_ocr` trả chuỗi `[LỖI: Chưa cấu hình GEMINI_API_KEY]` làm nội dung trang (không ném lỗi nên **không** rơi về Tesseract) |
| `OCR_GEMINI_MODELS` | `ocr_service` | Danh sách model OCR, phân tách bằng dấu phẩy (mặc định trong mã) |
| `DATA_INGESTION_DIR` | `run_pipeline` | Ghi đè thư mục dữ liệu trung gian |

## 7. Kiểm thử

Trong `tests/unit/` của chatbot: `test_hybrid_chunker.py`, `test_crawler_and_url_extractor.py`, `test_ingestion_sources.py`. **Chưa có test** cho `SupabaseEmbedder`, `PDFExtractor`/OCR và các endpoint `admin_ingest`.

## 8. Ghi chú kỹ thuật và giới hạn

- Crawler và PDF dùng `requests.get(..., verify=False)` (tắt kiểm chứng chứng chỉ SSL) và tắt cảnh báo `InsecureRequestWarning`.
- Cột `documents.chunk_count` được embedder ghi và API `/documents` đọc/sắp xếp, nhưng cột này chỉ được định nghĩa trong [db/schema_complete.sql](../../../../db/schema_complete.sql) (không có trong `schema_v2`); nếu DB chưa chạy file đó thì `upsert` documents sẽ lỗi.
- Ước lượng token bằng heuristic, không phải tokenizer của mô hình.
- OCR phụ thuộc Gemini API (hạn mức, độ trễ); giới hạn 30 trang mỗi PDF.
- Trạng thái tiến độ trong bộ nhớ, một tiến trình tại một thời điểm.
- Cập nhật tài liệu = xóa toàn bộ chunk cũ của tài liệu rồi nạp lại; không có cơ chế cập nhật từng phần.
