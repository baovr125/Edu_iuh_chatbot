# 🎓 IUH Academic Counseling Chatbot — Hệ sinh thái Microservices AI

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-38B2AC?logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![Kong](https://img.shields.io/badge/Kong-3.9-003459?logo=kong&logoColor=white)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-3-FF6600?logo=rabbitmq&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![MinIO](https://img.shields.io/badge/MinIO-S3-C72C48?logo=minio&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

> **Đề tài Khóa luận Tốt nghiệp** — hệ thống hỗ trợ sinh viên Trường Đại học Công nghiệp TP. Hồ Chí Minh (IUH):
> 🤖 **chatbot tư vấn học vụ** (RAG) · 🌐 **dịch thuật thời gian thực** (nhận diện ngôn ngữ, dịch chuyên ngành, phát âm) · 🃏 **học từ vựng bằng thẻ ghi nhớ lặp lại ngắt quãng (FSRS)**.
> Kiến trúc **Microservices** đi qua một API Gateway, giao tiếp bằng REST, SSE và sự kiện RabbitMQ.

## Bắt đầu nhanh

```bash
cp .env.example .env                       # điền SUPABASE_*, JWT_SECRET_KEY (≥ 32 ký tự), khóa LLM
python scripts/download_models.py          # tải model ONNX cho chatbot (không nằm trong git)
docker compose up -d --build
```

Mở **http://localhost:5173**. Trước đó cần chạy [db/schema_complete.sql](db/schema_complete.sql) trên Supabase và có GPU NVIDIA (xem [mục 7](#7-cài-đặt-và-vận-hành)).

| Muốn tìm hiểu | Đọc |
|---|---|
| Chatbot RAG, semantic cache, rerank | [services/academic_chatbot_service](services/academic_chatbot_service/README.md) |
| Nạp tri thức (crawl → chunk → embed) | [data_ingestion](services/academic_chatbot_service/app/data_ingestion/README.md) |
| Dịch, nhận diện ngôn ngữ, TTS | [services/realtime_translation_service](services/realtime_translation_service/README.md) |
| FSRS, AI sinh từ vựng, trò chơi | [services/flashcard_service](services/flashcard_service/README.md) |
| Đăng nhập, JWT | [services/auth_service](services/auth_service/README.md) |
| Cổng vào, bảo mật, rate-limit | [gateway](gateway/README.md) |
| Cơ sở dữ liệu | [db](db/README.md) |
| Giao diện | [frontend](frontend/README.md) |
| Triển khai demo công khai | [DEPLOY_QUICKSTART.md](DEPLOY_QUICKSTART.md) |

## Mục lục

1. [Chức năng](#1-chức-năng)
2. [Kiến trúc tổng thể](#2-kiến-trúc-tổng-thể)
3. [Các thành phần](#3-các-thành-phần)
4. [Công nghệ sử dụng](#4-công-nghệ-sử-dụng)
5. [Cấu trúc thư mục](#5-cấu-trúc-thư-mục)
6. [Bảo mật](#6-bảo-mật)
7. [Cài đặt và vận hành](#7-cài-đặt-và-vận-hành)
8. [Kiểm thử và CI](#8-kiểm-thử-và-ci)
9. [Quy ước phát triển](#9-quy-ước-phát-triển)
10. [Hạn chế và việc chưa xác minh](#10-hạn-chế-và-việc-chưa-xác-minh)
11. [Bản đồ tài liệu ↔ báo cáo khóa luận](#11-bản-đồ-tài-liệu--báo-cáo-khóa-luận)

---

## 1. Chức năng

| Phân hệ | Chức năng chính | Thuật toán / kỹ thuật nổi bật |
|---|---|---|
| **Chatbot tư vấn học vụ** | Hỏi đáp quy chế, học phí, học bổng, thủ tục; trích dẫn nguồn; trả lời streaming | Router phân loại ý định + tách truy vấn; **Hybrid Search (vector + full-text) hợp nhất bằng RRF**; **Cross-Encoder rerank**; Small-to-Big (Parent–Child); semantic cache hai tầng; prompt Self-RAG; context sandboxing |
| **Dịch thuật thời gian thực** | Dịch 10 ngôn ngữ, dịch theo 6 chuyên ngành, phân tích từ theo ngữ cảnh, phát âm | **NLLB-200 + CTranslate2**; nhận diện ngôn ngữ **fastText + Lingua + fusion hiệu chỉnh**; từ điển thuật ngữ + LLM; Lesk + WordNet; **edge-tts + kho âm thanh nội dung-định-địa-chỉ (CAS)** |
| **Flashcard** | Sổ thẻ 10 ngôn ngữ, ôn tập, AI sinh từ vựng, thư viện bộ từ, nhập Excel, trò chơi | **FSRS**; pipeline AI 3 bước SELECT→ENRICH→VERIFY; clone-on-start; chấm điểm trò chơi phía máy chủ |
| **Xác thực** | Đăng ký/đăng nhập, JWT, làm mới và thu hồi token | HS256, bcrypt, chống dò mật khẩu, fail-closed |
| **Quản trị** | Nạp tri thức (tải file/URL/quét website), quản lý từ điển chuyên ngành | Pipeline crawl → chunk → embed; OCR PDF scan |

## 2. Kiến trúc tổng thể

### 2.1. Sơ đồ hệ thống

```mermaid
flowchart TD
    Browser["Trình duyệt<br/>React 18 SPA"] -->|"HTTP / SSE · JWT"| Nginx["nginx (frontend)<br/>:5173 → 80"]
    Nginx -->|"/api"| Kong["Kong API Gateway :8000<br/>JWT · rate-limit · CORS · request-id"]

    subgraph Services["Microservices (FastAPI, Python 3.11)"]
        Auth["auth-service :8001"]
        Chat["academic-chatbot-service :8002<br/>ONNX bi-encoder + reranker"]
        Trans["realtime-translation-service :8003<br/>NLLB-200 (CTranslate2)"]
        Flash["flashcard-service :8005"]
    end

    Kong --> Auth
    Kong --> Chat
    Kong --> Trans
    Kong --> Flash

    subgraph Infra["Hạ tầng"]
        PG[("Supabase PostgreSQL<br/>pgvector · FTS · RLS")]
        Redis[("Redis 7")]
        MQ{{"RabbitMQ<br/>exchange chatbot_events"}}
        MinIO[("MinIO<br/>flashcard-audios · dictionary-audio")]
    end

    Auth --> PG
    Chat --> PG
    Chat --> Redis
    Flash --> PG
    Trans --> PG
    Trans --> Redis
    Trans --> MinIO
    Flash <--> MQ
    Trans <--> MQ

    Chat --> LLM1["vLLM / Ollama<br/>(OpenAI-compatible)"]
    Chat --> LLM2["Google Gemini"]
    Trans --> LLM3["Groq · Gemini"]
    Flash --> LLM3
    Trans --> TTS["Microsoft Edge TTS"]
```

- Chỉ **Kong (8000)** và **frontend (5173)** được publish ra máy chủ trong `docker-compose.yml`; các service nghiệp vụ không mở cổng. RabbitMQ, Redis, MinIO chỉ bind `127.0.0.1`.
- **Database-per-service ở mức quy ước:** cùng một PostgreSQL (Supabase) nhưng mỗi service chỉ dùng các bảng của mình ([db/README.md](db/README.md)); trao đổi giữa service qua REST hoặc RabbitMQ.
- Chi tiết định tuyến, plugin và timeout của gateway: [gateway/README.md](gateway/README.md).

### 2.2. Các kiểu giao tiếp

| Kiểu | Nơi dùng |
|---|---|
| **REST/JSON** | Mọi API; envelope `{"ok": bool, "data"?, "error"?}` |
| **SSE (Server-Sent Events)** | Chat streaming (`/api/v1/chat/messages/stream`), dịch streaming (`/api/v1/translate/stream`), tiến độ nạp tri thức (`/api/admin/ingest/status`) |
| **Sự kiện bất đồng bộ (RabbitMQ)** | Sinh âm thanh phát âm cho thẻ mới (xem 2.3) |

### 2.3. Luồng sự kiện: sinh âm thanh cho thẻ mới

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant FC as flashcard-service
    participant MQ as RabbitMQ (chatbot_events)
    participant RT as realtime-translation-service
    participant S3 as MinIO (flashcard-audios)

    FE->>FC: POST /cards | /cards/from-translation | import | from-generated
    FC->>FC: lưu thẻ, audio_url = đường dẫn CAS dự kiến
    FC-)MQ: publish flashcard.created {card_id, term, lang_code, ...}
    FC-->>FE: thẻ đã tạo (phản hồi ngay)
    MQ->>RT: queue realtime_tts_flashcard_generation
    RT->>S3: terms/{lang}_{md5}.mp3 đã tồn tại?
    alt chưa có
        RT->>RT: edge-tts tổng hợp giọng
        RT->>S3: upload MP3
    end
    RT-)MQ: publish flashcard.audio_ready {card_id, audio_url}
    MQ->>FC: queue flashcard_service_audio_ready
    FC->>FC: cập nhật flashcards.audio_url
```

### 2.4. Pipeline RAG của chatbot (tóm tắt)

```mermaid
flowchart LR
    Q["Câu hỏi"] --> G["Guardrail regex"]
    G --> R["Router: intent · tách ≤4 sub-query · need_retrieval"]
    R -- "xã giao" --> L["LLM"]
    R --> C{"Semantic cache<br/>Redis exact → pgvector + cross-encoder"}
    C -- HIT --> A["Trả lời"]
    C -- MISS --> H["Hybrid RRF (RPC) × N"] --> X["Cross-Encoder rerank"] --> P["Small-to-Big<br/>Parent sections"] --> S["Context sandbox<br/>+ prompt theo intent"] --> L
    L -->|"SSE, bóc thinking"| A
    A -.-> W["Ghi cache (Quality Gate)"]
```

Chi tiết ở [chatbot README](services/academic_chatbot_service/README.md).

## 3. Các thành phần

| Thành phần | Cổng | Đường dẫn qua Gateway | Tài liệu |
|---|---|---|---|
| **Kong API Gateway** | 8000 | — | [gateway/README.md](gateway/README.md) |
| **Auth Service** | 8001 | `/api/v1/auth/*` | [services/auth_service/README.md](services/auth_service/README.md) |
| **Academic Chatbot Service** | 8002 | `/api/v1/chat/*`, `/api/admin/*` | [README](services/academic_chatbot_service/README.md) · [pipeline nạp tri thức](services/academic_chatbot_service/app/data_ingestion/README.md) |
| **Realtime Translation Service** | 8003 | `/api/v1/translate/*`, `/api/v1/admin/dictionary*` | [README](services/realtime_translation_service/README.md) · [Language Detection](services/realtime_translation_service/LANGUAGE_DETECTION.md) · [Domain Detection](services/realtime_translation_service/DOMAIN_DETECTION.md) |
| **Flashcard Service** | 8005 | `/api/v1/flashcards/*` | [services/flashcard_service/README.md](services/flashcard_service/README.md) |
| **Frontend (React)** | 80 → 5173 | — | [frontend/README.md](frontend/README.md) |
| **Cơ sở dữ liệu** | — | — | [db/README.md](db/README.md) |
| **Scripts, đánh giá** | — | — | [scripts/README.md](scripts/README.md) |

Swagger UI (`/docs`) của chatbot, realtime và flashcard có sẵn ở chính cổng container (`8002`, `8003`, `8005`) nhưng các cổng này **không được publish** trong `docker-compose.yml`; để xem cần `docker compose exec` hoặc chạy service cục bộ. Auth-service tắt `/docs` mặc định (`ENABLE_API_DOCS=true` để bật khi phát triển).

## 4. Công nghệ sử dụng

| Lớp | Công nghệ (theo mã/cấu hình) | Dùng ở |
|---|---|---|
| Ngôn ngữ / khung | Python 3.11, FastAPI, Pydantic v2, Uvicorn | Tất cả service |
| Frontend | React 18, TypeScript 5, Vite 5, Tailwind CSS 3, TanStack Query 5, React Router 6 | `frontend/` |
| API Gateway | Kong 3.9.3 (DB-less), plugin `jwt`, `rate-limiting`, `cors`, `correlation-id`, `request-transformer` | `gateway/` |
| CSDL | PostgreSQL (Supabase) + `pgvector` (HNSW), Full-Text Search, `unaccent`, Row Level Security | `db/` |
| Cache | Redis 7 (`maxmemory 128mb`, `allkeys-lru`) | chatbot, realtime |
| Message broker | RabbitMQ 3 (`aio-pika`), exchange topic `chatbot_events` | flashcard, realtime |
| Object storage | MinIO (S3-compatible) | realtime |
| Embedding / rerank | `bkai-foundation-models/vietnamese-bi-encoder` (768d), `BAAI/bge-reranker-v2-m3`, `sentence-transformers`, ONNX Runtime (CUDA/CPU) | chatbot |
| LLM | vLLM/Ollama (API tương thích OpenAI), Google Gemini, Groq | chatbot, realtime, flashcard |
| Dịch máy | NLLB-200 distilled 600M, CTranslate2 | realtime |
| Nhận diện ngôn ngữ | fastText `lid.176`, Lingua | realtime |
| NLP | spaCy `en_core_web_sm`, NLTK WordNet, `pywsd` (Lesk) | realtime |
| TTS | `edge-tts` (Microsoft Edge Neural) | realtime |
| Lặp lại ngắt quãng | gói `fsrs` ≥ 6 | flashcard |
| Thu thập dữ liệu | `requests`, BeautifulSoup, `trafilatura`, PyMuPDF, Gemini (OCR), Tesseract (dự phòng) | chatbot (`data_ingestion`) |
| Xác thực | JWT HS256 (`python-jose`), `bcrypt` | auth + các service |
| Triển khai | Docker, Docker Compose (kèm lớp phủ prod / low-VRAM), Tailscale Funnel (tùy chọn) | gốc repo |
| Kiểm thử / CI | pytest, pytest-asyncio, pytest-cov, Vitest, Playwright (kiểm chứng UI), GitHub Actions | toàn repo |

## 5. Cấu trúc thư mục

Repo là một **monorepo**: mỗi microservice là một thư mục độc lập dưới `services/` (có `Dockerfile`, `requirements.txt`, `tests/` riêng), dùng chung gateway, lược đồ CSDL, file Compose và CI ở thư mục gốc. Cây chi tiết của từng service nằm trong README riêng (cột *Tài liệu* ở [mục 3](#3-các-thành-phần)).

### 5.1. Toàn cảnh

```text
IUH_Academic_Counseling_Chatbot/
├── docker-compose.yml               # Kong + RabbitMQ/Redis/MinIO + 4 service + frontend (doc-translation đang comment)
├── docker-compose.prod.yml          # lớp phủ triển khai demo (dùng .env.prod)
├── docker-compose.lowvram.yml       # lớp phủ cho GPU ít VRAM (realtime-translation)
├── .env.example · .env.prod.example # mẫu biến môi trường (không chứa bí mật; .env/.env.prod không commit)
│
├── gateway/                         # Kong 3.9 DB-less                                   → gateway/README.md
│   ├── kong.template.yml            #   route, JWT, rate-limit, CORS, upstream chatbot (health-check)
│   └── kong-entrypoint.sh           #   thế JWT_SECRET_KEY vào template khi container khởi động
│
├── db/                              # lược đồ Supabase/PostgreSQL + pgvector              → db/README.md
│   ├── schema_complete.sql          #   bản gộp schema_v2 + v3 + migration, chạy một lần trên Supabase SQL Editor
│   ├── schema_v2_hybrid_rag.sql     #   lược đồ nền mọi service (users, chat, chunks, cache, flashcard, từ điển) + RPC hybrid RRF
│   ├── schema_v3_parent_child_rag.sql #  bảng document_parents + RPC RRF cho Small-to-Big
│   └── migrations/002–007_*.sql     #   auth hardening, sinh từ AI, catalog, ngôn ngữ, trò chơi (flashcard)
│
├── services/
│   ├── auth_service/                # :8001  đăng ký/đăng nhập, phát hành JWT, hồ sơ, cài đặt
│   ├── academic_chatbot_service/    # :8002  RAG tư vấn học vụ (SSE) + app/data_ingestion/ (crawl → chunk → embed)
│   ├── realtime_translation_service/# :8003  dịch NLLB/LLM, chuyên ngành, phân tích từ, TTS (+ consumer RabbitMQ)
│   ├── flashcard_service/           # :8005  thẻ FSRS, sinh từ vựng AI, catalog, trò chơi (+ publisher RabbitMQ)
│   ├── doc_translation_service/     # :8004  dịch PDF/DOCX/PPTX (FastAPI + Celery) — TẠM KHÓA, xem 5.2
│   ├── models/lid.176.ftz           # model fastText dùng chung khi chạy service cục bộ
│   └── realtime_qa_report.md        # báo cáo QA của realtime-translation
│
├── frontend/                        # React 18 + Vite SPA, nginx.conf, Vercel config      → mục 5.3
│
├── evaluation/                      # MÃ đánh giá thực nghiệm chatbot (harness, judge, benchmark) → mục 5.4
├── evaluation_context/              # đặc tả, giao thức, báo cáo từng giai đoạn H3–H9 của đợt đánh giá
├── evaluation_result/               # gói 27 tệp kết quả chính thức (T1–T6, S1–S4) để viết báo cáo
│
├── scripts/                                                                           → scripts/README.md
│   ├── download_models.py           #   tải model ONNX/HF về hf_models/
│   ├── deploy_smoke.py · security_smoke_test.py   # kiểm tra nhanh sau triển khai / bảo mật qua Kong
│   ├── eval/                        #   retrieval_eval.py (Hit Rate@K, MRR), test_rag_benchmark.py
│   ├── e2e_flashcard/{api,ui}/      #   E2E flashcard qua Kong + chụp/kiểm tra giao diện (Playwright)
│   ├── generate_multi_centroids.py · visualize_*.ipynb
│
├── tests/e2e/theme_audit/           # đo tương phản màu giao diện sáng/tối
├── paper/                           # bài báo tham khảo (PDF)
├── .github/workflows/ci.yml         # ma trận pytest 5 service + Vitest + RAG benchmark + quality gate
├── run_tests.sh · run_tests.bat · pytest.ini · .pre-commit-config.yaml
├── DEPLOY.md · DEPLOY_QUICKSTART.md # triển khai demo công khai
├── run_mod.md                       # khởi động/dừng/xem log theo chế độ dev ↔ deploy
└── system-architechture-report.md   # báo cáo kiến trúc + kịch bản video kỹ thuật
```

Không nằm trong git (được `.gitignore` bỏ qua, sinh ra khi chạy): `hf_models/` (model ONNX của chatbot, tạo bởi `scripts/download_models.py`), `data/ingestion/` (parents/children JSON, markdown trung gian của pipeline nạp tri thức), `logs/academic_chatbot/<ngày>/` (log Markdown từng truy vấn), `frontend/screenshots-responsive/` (ảnh chụp kiểm tra giao diện, chỉ có trên máy phát triển), `.env`, `.env.prod`.

### 5.2. Bố cục chung của một backend service

Cả năm service Python theo cùng một khuôn phân lớp **router → service → client hạ tầng**:

```text
services/<tên_service>/
├── app/
│   ├── main.py        # tạo FastAPI app, lifespan (preload model, kết nối RabbitMQ…), middleware request-id, /health
│   ├── routers/       # khai báo endpoint, kiểm tra JWT/quyền, gọi lớp services
│   ├── schemas/       # Pydantic v2: hợp đồng request/response (ApiResult {ok, data, error})
│   ├── services/      # nghiệp vụ + truy cập Supabase/Redis/MinIO/LLM
│   └── utils/         # security (giải mã JWT), cors, logger, limiter/throttle…
├── tests/             # unit/ · integration/ · fixtures/ (Supabase/LLM giả lập)
└── Dockerfile · requirements.txt · pytest.ini
```

Phần riêng của từng service:

| Service | Module đặc thù | Thư mục phụ |
|---|---|---|
| `auth_service` | `config.py` (kiểm tra cấu hình khi khởi động), `services/auth_service.py` (bcrypt, JWT, Supabase), `utils/throttle.py` (khóa tạm khi đăng nhập sai) | `requirements.lock`, `requirements-dev.txt` |
| `academic_chatbot_service` | `services/rag_service.py` (rewriter, semantic cache 2 tầng, hybrid retrieval, rerank), `llm_generation_service.py` (luồng SSE), `llm_providers.py`, `guardrails/query_filter.py`, `prompts/prompt_templates.py`, `routers/{chat,sessions,admin_ingest}.py` | `app/data_ingestion/` (`crawlers/`, `extractors/`, `chunkers/hybrid_chunker.py`, `embedders/supabase_embedder.py`, `run_pipeline.py`) |
| `realtime_translation_service` | `translation_service.py` (NLLB → Groq → Gemini), `language_detection.py` + `fasttext_detector.py`, nhóm `domain_*.py` (dịch chuyên ngành), `word_analysis_service.py`, `tts_service.py`, `rabbitmq_consumer.py` (sinh âm thanh cho thẻ), `routers/admin_dictionary.py` | `models/` (NLLB CT2 int8, hiệu chỉnh nhận diện), `evaluation/` (BLEU/chrF, benchmark, Locust), `scripts/`, `tests/e2e/` |
| `flashcard_service` | `flashcard_service.py` + `fsrs_algorithm.py` (lập lịch FSRS), `vocab_pipeline.py` + `llm_client.py` + `vocab_quota.py` (sinh từ AI), `catalog_service.py`, `game_logic.py`/`game_service.py`, `excel_importer.py`, `rabbitmq_consumer.py` | `scripts/seed_catalog.py`, `evaluation/` (chất lượng từ vựng, prompt injection) |
| `doc_translation_service` | `celery_app.py` + `tasks/{pdf_worker,cleanup_worker}.py`, `services/pdf2zh/` (bộ dịch PDF giữ bố cục), `docx_pptx_service.py`, `scanned_pdf_service.py`, `glossary_*.py`, `utils/rabbitmq_publisher.py` | `benchmarks/`, `kaggle/` (worker vLLM trên Kaggle), `font_word/` |

> `doc_translation_service` **đang tạm khóa**: hai container `doc-translation-service`/`doc-translation-worker` bị comment trong `docker-compose.yml`, Kong trả `503` cho `/api/v1/documents` (plugin `request-termination`), frontend khóa trang dịch tài liệu. Mã và test vẫn được giữ và vẫn chạy trong CI.

### 5.3. Frontend

```text
frontend/src/
├── main.tsx · App.tsx         # khởi tạo theme, interceptor 401; Provider: Query → Auth → Settings → Chat → Router
├── router/AppRouter.tsx       # bảng route + RequireAuth / RequireAdmin
├── pages/                     # Login, Dashboard, Chat, Translation, DocumentTranslation, Flashcard, Profile, Settings, Admin
├── components/
│   ├── layout/                # MainLayout, Sidebar, TopBar, MobileNavDrawer
│   ├── chat/                  # ChatComposer, ChatMessageBubble, CitationBadge, ChatHistoryPanel…
│   ├── translation/           # TranslationBox, DomainSelector, WordAnalysisPopup, SaveFlashcardModal
│   ├── flashcards/            # StudyMode, CatalogView, LanguageLibrary; games/ (4 trò), modals/, ui/ (Fc*)
│   ├── dashboard/             # widget học tập, lịch học vụ, thẻ đến hạn, heatmap chuỗi ngày
│   └── admin/ · auth/ · ui/   # DictionaryAdmin, FormField, Modal, Combobox, BrandLogo…
├── services/                  # lớp DUY NHẤT gọi backend qua Kong (apiClient + *Service.ts)
├── hooks/                     # useAuth, useChat, useTranslation, useDashboard, hooks/flashcards/*
├── context/                   # ChatContext, SettingsContext
├── types/ · data/ · mock/     # kiểu dữ liệu chung, danh mục Khoa/Ngành IUH, dữ liệu mẫu
└── translations.ts            # chuỗi giao diện vi / en
frontend/tests/                # 56 file Vitest (component, hook, service, logic trò chơi, theme); thêm 2 file ở src/__tests__/
```

Chi tiết ở [frontend/README.md](frontend/README.md).

### 5.4. Đánh giá thực nghiệm chatbot

Ba thư mục ở gốc tách theo vai trò, đọc theo thứ tự ngược với thứ tự sinh ra:

| Thư mục | Nội dung | Dành cho |
|---|---|---|
| [`evaluation_result/`](evaluation_result/README.md) | 27 tệp đã chọn lọc: báo cáo H9, `claims_ledger`, bảng chính thức T1–T6/S1–S4, JSON số liệu, bảng hiệu chỉnh của người chấm, tập đánh giá cuối | người viết báo cáo / phản biện |
| [`evaluation_context/`](evaluation_context/README.md) | `specs/` (lược đồ DB, RPC, prompt, cache, môi trường), `protocols/` (giao thức chấp nhận judge, quy tắc loại trừ, hash đăng ký trước), `reports/` (H3–H9) | người cần hiểu phương pháp |
| [`evaluation/`](evaluation/README.md) | mã tái lập: `benchmarks/` (cache, routing/guardrail, hybrid retrieval, streaming, E2E), `judge/` (LLM-as-a-Judge + numeric veto), `data_gen/`, `review/`, `run/`, `data/`, `results/`, `runs/eval_set_final/` (4 cấu hình `raw_base`, `dense_rag`, `full_iuh`, `oracle_context`), `ast_leakage_detector.py` | người chạy lại thực nghiệm |

Các service khác có thư mục đánh giá riêng bên trong service: `evaluation/` (realtime-translation, flashcard), `benchmarks/` + `eval_pipeline.py` (doc-translation).

## 6. Bảo mật

| Biện pháp | Chi tiết |
|---|---|
| Xác thực | JWT HS256 do auth-service ký; Kong kiểm chữ ký, `iss`, **bắt buộc `exp`**, tuổi tối đa 24 giờ; mỗi service giải mã lại ([auth README](services/auth_service/README.md)) |
| Phân quyền | Quyền `admin` do từng service kiểm tra từ claim `role` đã ký; không tin `X-User-ID`/`X-User-Role` (Kong xóa các header này) |
| Chống lạm dụng | Rate-limit toàn cục 1000 req/phút/IP; `/login` và `/register` 10/phút (100/giờ); TTS 100/phút; sinh từ AI 6/phút (60/giờ); auth-service khóa tạm sau nhiều lần đăng nhập sai |
| Dữ liệu | Supabase dùng khóa **service-role** ở server; RLS bật và không có policy ⇒ `anon` không đọc/ghi được ([db/README.md](db/README.md)) |
| Prompt injection | Chatbot: regex chặn jailbreak/thẻ cấu trúc, bọc ngữ cảnh trong `<retrieved_context>`; Flashcard: `<user_input>` fence + ép JSON schema |
| Cấu hình | Service từ chối khởi động nếu `JWT_SECRET_KEY` thiếu, < 32 ký tự hoặc là giá trị mẫu; không commit `.env`/`.env.prod` |
| Mạng | Chỉ Kong và frontend được publish; hạ tầng bind `127.0.0.1` |

Hạn chế bảo mật đã biết (HS256 dùng chung bí mật, thu hồi token chưa lan sang Kong/các service khác, chưa xác minh email/MSSV, chưa có CSP…) được nêu ở [auth README §9](services/auth_service/README.md#9-ghi-chú-kỹ-thuật).

## 7. Cài đặt và vận hành

### 7.1. Yêu cầu

- Docker Engine + Docker Compose v2 (lớp phủ prod cần Compose ≥ 2.24), Python 3.11+, Node.js 22 (chạy frontend/test cục bộ).
- **GPU NVIDIA** + NVIDIA Container Toolkit cho chatbot (ONNX CUDA) và realtime (NLLB float16). Máy ~6 GB VRAM dùng lớp phủ [docker-compose.lowvram.yml](docker-compose.lowvram.yml) (chuyển NLLB sang CPU INT8; xem ghi chú đo VRAM trong file đó).
- Tài khoản Supabase đã chạy [db/schema_complete.sql](db/schema_complete.sql) (xem [db/README.md](db/README.md)), khóa LLM (Gemini/Groq) hoặc endpoint vLLM/Ollama.

Giới hạn tài nguyên khai báo trong `docker-compose.yml`:

| Container | CPU | RAM | GPU |
|---|---|---|---|
| kong-gateway | 0.5 | 256 MB | — |
| rabbitmq | 0.5 | 256 MB | — |
| redis | 0.3 | 128 MB | — |
| minio | 0.5 | 256 MB | — |
| auth-service | 0.4 | 256 MB | — |
| academic-chatbot-service | 4.0 | 4.5 GB | 1 |
| realtime-translation-service | 2.0 | 3.5 GB | 1 |
| flashcard-service | 0.4 | 512 MB | — |
| frontend | 0.2 | 128 MB | — |

### 7.2. Cấu hình

```bash
cp .env.example .env     # rồi điền giá trị thật; KHÔNG commit .env
```

Biến bắt buộc/quan trọng (tên biến, không ghi giá trị): `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (và/hoặc `SUPABASE_KEY`), `JWT_SECRET_KEY` (≥ 32 ký tự; sinh bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`), `GEMINI_API_KEY`, `GROQ_API_KEY`, `LLM_PROVIDER` / `OPENAI_BASE_URL` / `OPENAI_MODEL_NAME`. Danh sách đầy đủ và ý nghĩa nằm trong [.env.example](.env.example) và README của từng service.

### 7.3. Chạy toàn bộ hệ thống

```bash
python scripts/download_models.py          # tải model ONNX cho chatbot vào hf_models/ (không nằm trong git)
docker compose up -d --build
docker compose ps
docker compose logs -f academic-chatbot-service
```

| Địa chỉ | Dịch vụ |
|---|---|
| http://localhost:5173 | Frontend |
| http://localhost:8000 | Kong (mọi API) |
| http://127.0.0.1:15672 | RabbitMQ Management (tài khoản dev mặc định chỉ để phát triển cục bộ) |
| http://127.0.0.1:9001 | MinIO Console (tài khoản dev mặc định chỉ để phát triển cục bộ) |

Trước lần chạy đầu: tạo admin bằng cách gán thủ công cột `users.role = 'admin'` trong DB (không có API tạo admin); nạp kho tri thức qua trang `/admin` hoặc [CLI](services/academic_chatbot_service/app/data_ingestion/README.md#5-chạy-bằng-cli); nạp bộ từ flashcard hệ thống bằng `python -m scripts.seed_catalog` (trong `services/flashcard_service`).

### 7.4. Chạy riêng từng service để debug

Mỗi service có mục "Chạy và triển khai" trong README của mình (lệnh `uvicorn app.main:app --port <cổng> --reload`). Frontend: `cd frontend && npm install && npm run dev` (proxy `/api` → `http://localhost:8000`).

### 7.5. Triển khai demo công khai

Lớp phủ [docker-compose.prod.yml](docker-compose.prod.yml) + `.env.prod` (mẫu: [.env.prod.example](.env.prod.example)), có thể đưa ra internet bằng Tailscale Funnel. Hướng dẫn từng bước: [DEPLOY_QUICKSTART.md](DEPLOY_QUICKSTART.md); kiến trúc, sự cố và hạn chế: [DEPLOY.md](DEPLOY.md); vận hành hằng ngày: [run_mod.md](run_mod.md). Kiểm tra nhanh sau triển khai: `python scripts/deploy_smoke.py`.

## 8. Kiểm thử và CI

Kết quả chạy thật ngày 2026-11-17 (Windows, Python 3.11.8, Node 24; không có stack Docker chạy kèm):

| Phân hệ | Thư mục test | Kết quả |
|---|---|---|
| auth-service | `services/auth_service/tests` | 127 passed, **1 failed**: `TestLogin.test_login_failure_is_logged_without_password` (không bắt được log `login_failed`; lỗi có sẵn, chưa sửa) |
| academic-chatbot-service | `services/academic_chatbot_service/tests` | 158 passed |
| realtime-translation-service | `services/realtime_translation_service/tests` | 447 passed, 7 skipped (E2E giao diện `tests/e2e/`, cần backend `:8000` và Selenium) |
| flashcard-service | `services/flashcard_service/tests` | 867 passed |
| doc-translation-service | `services/doc_translation_service/tests` | 53 passed |
| Công thức metric RAG | `scripts/eval/test_rag_benchmark.py` | 4 passed |
| Frontend | `frontend/tests` (56 file), `frontend/src/__tests__` (2 file) | 698 passed / 58 file |

```bash
./run_tests.sh all            # hoặc: auth | academic | realtime | doc | flashcard | frontend | eval   (Windows: run_tests.bat …)
pytest services/<tên_service>/tests -v --cov=services/<tên_service>/app
cd frontend && npx vitest run
```

- Chạy từng service trong **một phiên pytest riêng** (5 service cùng dùng package `app`). Dùng lệnh `pytest` như trên, **không** dùng `python -m pytest` ở gốc repo: cách đó đưa gốc repo vào `sys.path`, package `evaluation/` ở gốc che mất `evaluation/` của realtime và gây lỗi lúc thu thập test. Trên Windows nên đặt `PYTHONUTF8=1` (test chatbot đọc file UTF-8).
- [.github/workflows/ci.yml](.github/workflows/ci.yml): ma trận backend 5 service (pytest + coverage), job `rag-eval-benchmark`, job Vitest cho frontend, job `quality-gate-verdict` chờ ba job trên.
- `.pre-commit-config.yaml` chạy `run_tests.sh` ở bước commit. **`run_tests.sh` chỉ báo coverage, không áp ngưỡng tối thiểu** (ghi rõ trong đầu file); riêng `run_tests.bat auth` có `--cov-fail-under=80`.
- Job `rag-eval-benchmark` / target `eval` chạy [scripts/eval/test_rag_benchmark.py](scripts/eval/test_rag_benchmark.py): kiểm tra **công thức** Hit Rate/MRR/Precision trên dữ liệu mẫu viết cứng. Kết quả đánh giá RAG thật của chatbot nằm ở [evaluation_result/](evaluation_result/README.md) (mục 5.4), không chạy trong CI.
- Test chạy thủ công (cần hệ thống đang chạy, ngoài CI): E2E flashcard [scripts/e2e_flashcard/](scripts/e2e_flashcard/README.md), đo tương phản [tests/e2e/theme_audit/](tests/e2e/theme_audit/README.md), `scripts/deploy_smoke.py`, `scripts/security_smoke_test.py`.
- **Chưa có/chưa đủ:** test cho `admin_ingest`/OCR/embedder, hybrid memory, test hệ thống đầu-cuối chạy trong CI.
- Số liệu đo thật hiện có trong repo: Flashcard [evaluation/results/REPORT.md](services/flashcard_service/evaluation/results/REPORT.md); Realtime [tests/test_results/](services/realtime_translation_service/tests/test_results/README.md), [LANGUAGE_DETECTION.md §5](services/realtime_translation_service/LANGUAGE_DETECTION.md#5-số-đo-đã-có-chạy-trên-máy-phát-triển-cpu), [DOMAIN_DETECTION.md §6](services/realtime_translation_service/DOMAIN_DETECTION.md#6-dữ-liệu-đánh-giá-và-kết-quả-đo). Các tài liệu này tự ghi nhận hạn chế của bộ dữ liệu.

## 9. Quy ước phát triển

1. **Bố cục service:** `routers/` (HTTP, phân quyền) → `schemas/` (Pydantic) → `services/` (nghiệp vụ, mô hình) → `utils/` (logger, JWT, CORS…). Một số service có thêm `guardrails/`, `prompts/`, `data_ingestion/`.
2. **Envelope phản hồi:** `{"ok": true, "data": …}` / `{"ok": false, "error": {…}}`. Auth và flashcard dùng `error.message` (+ `code`/`field`); chatbot dùng `ApiResult`.
3. **`utils/security.py`** (xác thực JWT) và `utils/cors.py` được giữ **giống hệt** ở bốn service chatbot, flashcard, realtime và doc-translation (auth-service tự ký/giải mã token trong `services/auth_service/app/services/auth_service.py`); sửa phải đồng bộ cả bốn bản.
4. **Database-per-service theo quy ước:** mỗi service chỉ truy cập bảng của mình; xem [db/README.md](db/README.md).
5. **Không commit bí mật:** `.env`, `.env.prod` nằm trong `.gitignore`; chỉ commit file `*.example`.
6. **Frontend:** TypeScript; mọi lời gọi backend đi qua `src/services/`.

## 10. Hạn chế và việc chưa xác minh

Tổng hợp từ các README thành phần (xem chi tiết ở từng nơi):

- **Cơ sở dữ liệu:** `match_past_messages` (RPC), `messages.embedding`, `documents.chunk_count` trước đây chưa có SQL; nay đã có trong [db/schema_complete.sql](db/schema_complete.sql) nhưng **cần chạy file này trên Supabase** và xác nhận ngữ nghĩa `match_past_messages` (suy ra từ mã gọi). DB đang chạy được nạp từ file cũ (RLS tắt, thiếu cột) chưa được cập nhật cho đến khi chạy ([db/README.md §6](db/README.md#6-đối-tượng-db-mà-code-cần-nhưng-trước-đây-chưa-có-sql)).
- **Chatbot:** quyền sở hữu phiên chưa được kiểm trong `GET messages`/`PATCH`/`DELETE` session; chưa có endpoint feedback; `get_adaptive_candidate_count` chưa được pipeline gọi; file centroid chưa được nạp; cache theo sub-query đầu ([README §10](services/academic_chatbot_service/README.md#10-ghi-chú-kỹ-thuật-và-giới-hạn)).
- **Realtime:** model Groq mặc định cho dịch dự phòng bị ghi nhận 404 với khóa hiện tại; consumer RabbitMQ không thử lại; `/tts` và `/audio` công khai ([README §9](services/realtime_translation_service/README.md#9-ghi-chú-kỹ-thuật-và-giới-hạn)).
- **Flashcard:** chất lượng AI chưa đo hàng loạt cho 8 ngôn ngữ ngoài tiếng Anh; bộ từ hệ thống chưa được biên tập viên duyệt ([README §9](services/flashcard_service/README.md#9-ghi-chú-kỹ-thuật-và-giới-hạn)).
- **Frontend:** lịch sử dịch trong bộ nhớ; một số khối Dashboard là dữ liệu mẫu ([README §7](frontend/README.md#7-giới-hạn-và-dữ-liệu-mẫu)).
- **Triển khai:** Dockerfile của chatbot chạy root và chưa có `HEALTHCHECK`; rate-limit của Kong dùng bộ đếm cục bộ.

## 11. Bản đồ tài liệu ↔ báo cáo khóa luận

> Mọi mô tả trong README được đối chiếu với mã nguồn; tính năng và số liệu không truy được nguồn trong repo đã bị loại.

README là tài liệu kỹ thuật độc lập, **không** theo bố cục báo cáo. Bảng dưới chỉ ra nơi lấy thông tin cho từng mục của báo cáo và mã nguồn cần kiểm chứng. Đường dẫn tính từ thư mục gốc repo. Cột "Trạng thái": **Có** = lấy được từ repo; **Một phần** = có nhưng cần bổ sung/xác nhận; **Ngoài repo** = phải nghiên cứu hoặc thu thập riêng.

### Chương 1 — Tổng quan đề tài

| Mục | Thông tin cần lấy | README nguồn | Source cần tham khảo | Trạng thái |
|---|---|---|---|---|
| Lý do chọn đề tài, khảo sát giải pháp hiện có | Hiện trạng chatbot học vụ, công cụ dịch, ứng dụng flashcard | — | `paper/` (7 PDF tham khảo; đối chiếu tiêu đề trước khi trích) | **Ngoài repo** |
| Mục tiêu, đối tượng, phạm vi | Danh sách chức năng đã triển khai | README này §1, §3 | — | Có |
| Phương pháp nghiên cứu | Cách thiết kế, thực nghiệm | README này §5.4; [evaluation_result](evaluation_result/README.md) | `evaluation_result/02_methodology_and_specs/`, `evaluation/` các service | Có (chatbot); Một phần (các service khác) |
| Đóng góp chính | Kỹ thuật đã cài đặt | README này §1; từng README | Các file ở Chương 4 | Có |
| Bố cục báo cáo | — | — | — | Ngoài repo |

### Chương 2 — Cơ sở lý thuyết và công nghệ

| Mục | Thông tin cần lấy | README nguồn | Source cần tham khảo | Trạng thái |
|---|---|---|---|---|
| LLM, Transformer | Mô hình dùng thực tế (Qwen qua vLLM/Ollama, Gemini, Groq `gpt-oss-120b`/`qwen`) | [Chatbot §4.7](services/academic_chatbot_service/README.md#47-nhà-cung-cấp-llm-llm_providerspy), [Flashcard §3.4](services/flashcard_service/README.md#34-pipeline-sinh-từ-vựng-bằng-ai-vocab_pipelinepy) | `llm_providers.py`, `llm_client.py` | Có (lý thuyết Transformer: ngoài repo) |
| Prompt Engineering | Persona, luật theo intent, few-shot, Arithmetic CoT, Self-RAG tags | [Chatbot §4.5–4.6](services/academic_chatbot_service/README.md#45-dựng-ngữ-cảnh-và-prompt) | `prompts/prompt_templates.py` | Có |
| RAG, Advanced RAG | Router, multi-query, hybrid, rerank, small-to-big, cache | [Chatbot §4.2–4.4](services/academic_chatbot_service/README.md#42-router--query-rewriter-generate_standalone_query) | `services/rag_service.py` | Có |
| Bi-Encoder, Cross-Encoder | `vietnamese-bi-encoder` 768d; `bge-reranker-v2-m3`; ngưỡng 0.20/0.65/0.80 | [Chatbot §4.3, §4.4, §4.8](services/academic_chatbot_service/README.md#48-mô-hình-ml-cục-bộ) | `rag_service.py` | Có |
| Vector Search, HNSW, pgvector | Chỉ mục HNSW `m=16, ef_construction=64`, cosine | [db §5](db/README.md#5-chỉ-mục-và-hàm-rpc-đáng-chú-ý) | `db/schema_complete.sql` | Có |
| FTS (không phải BM25 chuẩn), Hybrid, RRF | `ts_rank_cd` + `websearch_to_tsquery`, `RRF = 1/(60+rank)` | [db §5.2](db/README.md#52-hàm-rpc) | `db/schema_complete.sql` | Có (xác nhận bản RPC đang chạy trên Supabase — mục 10) |
| Chunking, PDF/HTML/OCR | Parent–Child, bảng, trafilatura, PyMuPDF, Gemini OCR | [Ingestion](services/academic_chatbot_service/app/data_ingestion/README.md) | `chunkers/hybrid_chunker.py`, `crawlers/*` | Có |
| NLLB-200, CTranslate2 | Model, tokenizer, `translate_batch`, float16/int8 | [Realtime §3.1](services/realtime_translation_service/README.md#31-dịch-thường--post-text) | `services/llm_service.py`, `translation_service.py` | Có |
| Language Detection | fastText + Lingua + fusion + hiệu chỉnh | [LANGUAGE_DETECTION.md](services/realtime_translation_service/LANGUAGE_DETECTION.md) | `services/language_detection.py` | Có |
| Neural TTS | edge-tts, bảng giọng | [Realtime §3.6](services/realtime_translation_service/README.md#36-text-to-speech-và-kho-âm-thanh-cas) | `services/tts_service.py` | Có |
| Spaced Repetition (SM-2, FSRS) | FSRS có; **SM-2 không được cài đặt** | [Flashcard §3.1](services/flashcard_service/README.md#31-lập-lịch-fsrs-fsrs_algorithmpy) | `services/fsrs_algorithm.py` | Có (FSRS); lý thuyết SM-2/so sánh: **Ngoài repo** |
| Microservices, Database-per-service, API Gateway | Kiến trúc, route, plugin | README này §2; [gateway](gateway/README.md); [db §2–3](db/README.md#2-nguyên-tắc-thiết-kế) | `docker-compose.yml`, `gateway/kong.template.yml` | Có |
| Message Broker, Redis, MinIO, CAS | Exchange/queue, khóa Redis, khóa CAS | README này §2.3; [Realtime §3.6–3.7, §5](services/realtime_translation_service/README.md#37-tích-hợp-sự-kiện-rabbitmq); [Flashcard §3.9](services/flashcard_service/README.md#39-tích-hợp-sự-kiện-rabbitmq) | `rabbitmq_consumer.py` (2 service), `cache_service.py` | Có |
| JWT | Claims, vòng đời phiên, thu hồi | [Auth §4](services/auth_service/README.md#4-cơ-chế-xác-thực) | `auth_service/app/services/auth_service.py`, `utils/security.py` | Có |
| FastAPI, React, PostgreSQL, RabbitMQ… | Phiên bản và vai trò | README này §4 | `requirements*.txt`, `frontend/package.json` | Có |

### Chương 3 — Phân tích và thiết kế hệ thống

| Mục | Thông tin cần lấy | README nguồn | Source cần tham khảo | Trạng thái |
|---|---|---|---|---|
| Phân tích yêu cầu, Use Case | Chức năng theo vai trò (public / student / admin) | README này §1; [Auth §3.2](services/auth_service/README.md#32-quy-tắc-đăng-ký); [Frontend §3](frontend/README.md#3-trang-và-route) | `frontend/src/router/AppRouter.tsx` | Một phần (sơ đồ use case do tác giả vẽ) |
| Kiến trúc Microservices, REST/SSE/Event | Sơ đồ hệ thống, luồng sự kiện | README này §2 | `docker-compose.yml` | Có |
| Kiến trúc phân lớp | `routers/schemas/services/utils` | README này §9; README từng service | Cây thư mục các service | Có |
| Deployment | Compose, tài nguyên, prod overlay, low-VRAM | README này §7; [DEPLOY.md](DEPLOY.md) | `docker-compose*.yml`, `Dockerfile` | Có |
| Database Design | ERD, chỉ mục, RLS, migration | [db/README.md](db/README.md) | `db/*.sql` | Có (`db/schema_complete.sql`; xem mục 10) |
| API Design | Bảng endpoint từng service | Mục "API" của từng README | `routers/*.py` | Có |
| Security Design | JWT, Kong, rate-limit, RLS, prompt injection | README này §6; [Auth §9](services/auth_service/README.md#9-ghi-chú-kỹ-thuật); [Gateway](gateway/README.md) | `utils/security.py`, `query_filter.py`, `kong.template.yml` | Có |
| UI Design | Route, thành phần, theme, trợ năng | [Frontend](frontend/README.md) | `frontend/src/pages`, `frontend/screenshots-responsive/` (chỉ có trên máy phát triển, không trong git) | Có |

### Chương 4 — Xây dựng hệ thống

| Mục | Thông tin cần lấy | README nguồn | Source cần tham khảo | Trạng thái |
|---|---|---|---|---|
| Pipeline thu thập và xử lý tri thức | Crawl, OCR, chunk, embed, API admin | [Ingestion](services/academic_chatbot_service/app/data_ingestion/README.md) | `data_ingestion/*`, `routers/admin_ingest.py` | Có |
| Academic Chatbot Service | Vòng đời request, semantic cache, retrieval, SSE | [Chatbot](services/academic_chatbot_service/README.md) | `llm_generation_service.py`, `rag_service.py` | Có |
| Realtime Translation Service | Dịch, nhận diện, chuyên ngành, TTS | [Realtime](services/realtime_translation_service/README.md) | `app/services/*` | Có |
| Flashcard Service | FSRS, hàng đợi, AI sinh từ, trò chơi | [Flashcard](services/flashcard_service/README.md) | `app/services/*` | Có |
| Auth Service và Kong | Xác thực, route, plugin | [Auth](services/auth_service/README.md), [Gateway](gateway/README.md) | `auth_service/app`, `gateway/` | Có |
| Frontend | Trang, SSE, trạng thái | [Frontend](frontend/README.md) | `frontend/src` | Có |
| Deployment | Compose, nginx, Tailscale | README này §7; [DEPLOY_QUICKSTART.md](DEPLOY_QUICKSTART.md) | `docker-compose*.yml`, `frontend/nginx.conf` | Có |

### Chương 5 — Kiểm thử và đánh giá

| Mục | Thông tin cần lấy | README nguồn | Source cần tham khảo | Trạng thái |
|---|---|---|---|---|
| Test suite hiện có | Thư mục, nhóm test, cách chạy, kết quả chạy | README này §8; mục "Kiểm thử" từng README | `*/tests`, `ci.yml` | Có (kết quả chạy ngày 2026-11-17 ở §8) |
| Đánh giá nhận diện ngôn ngữ / chuyên ngành | Accuracy, F1, độ trễ, bộ dữ liệu | [LANGUAGE_DETECTION.md §5](services/realtime_translation_service/LANGUAGE_DETECTION.md#5-số-đo-đã-có-chạy-trên-máy-phát-triển-cpu), [DOMAIN_DETECTION.md §6](services/realtime_translation_service/DOMAIN_DETECTION.md#6-dữ-liệu-đánh-giá-và-kết-quả-đo) | `services/realtime_translation_service/evaluation/`, `tests/test_results/` | Một phần (tài liệu tự nêu là số liệu phát triển) |
| Đánh giá AI sinh từ vựng | So sánh 1 lời gọi vs 3 bước, IPA, injection | [Flashcard §3.4](services/flashcard_service/README.md#34-pipeline-sinh-từ-vựng-bằng-ai-vocab_pipelinepy) | `flashcard_service/evaluation/results/REPORT.md` | Một phần (một người chấm, mẫu nhỏ) |
| Đánh giá RAG chatbot (truy xuất, chất lượng trả lời, an toàn, độ trễ) | 6 bảng chính thức T1–T6 và 4 phân tích độ nhạy S1–S4 trên 4 cấu hình (`raw_base`, `dense_rag`, `full_iuh`, `oracle_context`); bộ dữ liệu N = 227 câu (CAL 55 / TEST 172), 908 bản ghi; LLM-as-a-Judge + phủ quyết số học; hiệu chuẩn với 2 người chấm | README này §5.4; [evaluation_result/README.md](evaluation_result/README.md) | `evaluation_result/01_executive_reports/` (`main_evaluation_table.md`, `claims_ledger.md`, `H9_final_evaluation_report.md`), `evaluation_result/03_quantitative_json/` | Có |
| Phần cần bổ sung kiểm thử | `admin_ingest`, OCR, embedder, hybrid memory, e2e trong CI | README này §8, §10 | — | Có (danh sách) |

### Chương 6 — Kết luận và hướng phát triển

| Mục | Thông tin cần lấy | README nguồn | Source cần tham khảo | Trạng thái |
|---|---|---|---|---|
| Chức năng đã triển khai | Bảng ở §1 | README này §1 | — | Có |
| Hạn chế kỹ thuật | Mục "Ghi chú kỹ thuật và giới hạn" của từng README | README này §10 | — | Có |
| Hướng phát triển | Xác minh email/MSSV, quên mật khẩu, RS256/JWKS, Redis cho bộ đếm, endpoint feedback, kiểm tra chủ sở hữu phiên, đánh giá RAG, kiểm duyệt bộ từ… | Mục hạn chế của từng README | — | Có cơ sở từ mã nguồn |

---

<div align="center">
  <sub>Đồ án Khóa luận Tốt nghiệp — Ngành Công nghệ Thông tin — Trường Đại học Công nghiệp TP. Hồ Chí Minh (IUH).</sub>
</div>
