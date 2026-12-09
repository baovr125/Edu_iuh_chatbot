# Cơ sở dữ liệu (`db/`)

Thư mục chứa schema SQL và các migration của hệ thống. Cơ sở dữ liệu là **PostgreSQL do Supabase cung cấp** (có extension `pgvector`). Các microservice truy cập qua thư viện `supabase-py` (PostgREST + RPC), **không** kết nối trực tiếp bằng SQL, trừ script nạp dữ liệu cũ trong [scripts/](../scripts/README.md).

> **Dùng file nào?** Hãy dùng [schema_complete.sql](schema_complete.sql): một file idempotent, không xóa dữ liệu, chạy được trên cả DB mới lẫn DB đã có (kể cả bản cũ có RLS đang tắt). Các file `schema_v2`, `schema_v3`, `migrations/*` được giữ làm lịch sử và để tham chiếu từng bước. Các đối tượng mà mã nguồn cần nhưng trước đây chưa có SQL được liệt kê ở mục [6](#6-đối-tượng-db-mà-code-cần-nhưng-trước-đây-chưa-có-sql).

## 1. Nội dung thư mục

| File | Vai trò |
|---|---|
| [schema_complete.sql](schema_complete.sql) | **Schema hoàn chỉnh** gộp `schema_v2` + `schema_v3` + migration 002–007 + `match_past_messages`, `messages.embedding`, `documents.chunk_count`. Chỉ gồm 4 service đang chạy. Không có `DROP TABLE`. Bật RLS và thu quyền `anon`/`authenticated` ở cuối file. |
| [schema_v2_hybrid_rag.sql](schema_v2_hybrid_rag.sql) | Schema tổng hợp: extension, bảng, trigger, chỉ mục (B-Tree, GIN, HNSW), hàm RPC, RLS. **Bắt đầu bằng `DROP TABLE ... CASCADE`** — chỉ chạy trên DB mới hoặc khi muốn dựng lại từ đầu. |
| [schema_v3_parent_child_rag.sql](schema_v3_parent_child_rag.sql) | Bổ sung bảng `document_parents`, cột `document_chunks.parent_id`, và **thay thế** hàm `match_chunks_hybrid_rrf` bằng bản trả về cả nội dung parent (Small-to-Big). Chạy **sau** `schema_v2`. |
| [migrations/002_auth_hardening.sql](migrations/002_auth_hardening.sql) | Cột `users.token_version`; bật RLS cho mọi bảng `public`; thu quyền `anon`/`authenticated`. Idempotent. |
| [migrations/003_flashcard_ai_generation.sql](migrations/003_flashcard_ai_generation.sql) | Cột `flashcards.example_translation/level/source`; bảng `vocab_generation_usage`. |
| [migrations/004_flashcard_catalog.sql](migrations/004_flashcard_catalog.sql) | Thư viện bộ từ hệ thống: cột `is_system/status/category/level/slug/origin_deck_id` của `flashcard_decks` và các chỉ mục UNIQUE một phần. |
| [migrations/005_flashcard_languages.sql](migrations/005_flashcard_languages.sql) | Flashcard theo ngôn ngữ: `lang_confirmed`, `is_default`, `flashcards.target_lang`. |
| [migrations/006_flashcard_games.sql](migrations/006_flashcard_games.sql) | Bảng `flashcard_game_sessions` (lịch sử ván chơi). |
| [migrations/007_flashcard_game_shooter.sql](migrations/007_flashcard_game_shooter.sql) | Mở rộng ràng buộc `CHECK` của `game` để có thêm `'shooter'`. |

> Không có migration `001`. Nội dung nền tảng nằm trong `schema_v2`.

### Thứ tự áp dụng

- **Khuyến nghị (mọi trường hợp):** chạy duy nhất `schema_complete.sql` trong Supabase SQL Editor. Trước khi chạy, bảo đảm `.env` có `SUPABASE_SERVICE_ROLE_KEY` và các service đã dùng khóa đó, vì file này bật RLS và thu quyền `anon` (bản cũ từng `DISABLE ROW LEVEL SECURITY` và `GRANT ALL ... TO anon`).
- **Cách cũ (từng file):** `schema_v2_hybrid_rag.sql` (**xóa dữ liệu**, chỉ cho DB mới) → `schema_v3_parent_child_rag.sql` → `migrations/006` → `migrations/007`. `schema_v2` đã gộp sẵn nội dung migration 002–005; `flashcard_game_sessions` không nằm trong `schema_v2` nên `006`, `007` vẫn phải chạy. Cách này **không** tạo `match_past_messages`, `messages.embedding`, `documents.chunk_count`.

## 2. Nguyên tắc thiết kế

- **Database-per-service ở mức quy ước:** mọi service dùng chung một PostgreSQL/Supabase nhưng mỗi service chỉ đọc/ghi các bảng thuộc phạm vi của mình (bảng ở mục 3). Trao đổi giữa service đi qua REST hoặc RabbitMQ, không đọc chéo bảng.
- **Bảo mật:** RLS được bật trên mọi bảng và **không tạo policy**. Chỉ khóa `service_role` (bypass RLS) của các microservice truy cập được; `anon`/`authenticated` bị thu quyền (xem `schema_complete.sql` mục 8–9, tương ứng `schema_v2` mục 5 và `migrations/002`). Khóa service-role tuyệt đối không đưa ra frontend.
- **Vector 768 chiều** cho bảng thuộc chatbot (mô hình `bkai-foundation-models/vietnamese-bi-encoder`), chỉ mục **HNSW** `vector_cosine_ops` (`m=16`, `ef_construction=64`).

## 3. Phân chia bảng theo service

| Service | Bảng đọc/ghi |
|---|---|
| auth-service | `users` (`password_resets` có trong schema nhưng **chưa được code sử dụng**) |
| academic-chatbot-service | `documents`, `document_parents`, `document_chunks`, `semantic_cache`, `conversations`, `messages` |
| flashcard-service | `flashcard_decks`, `flashcards`, `review_logs`, `vocab_generation_usage`, `flashcard_game_sessions` |
| realtime-translation-service | `domain_dictionaries` (từ điển chuyên ngành; cập nhật qua API admin) |

## 4. Sơ đồ quan hệ (ERD)

Chỉ vẽ các bảng thuộc bốn service đang chạy, cột rút gọn. Định nghĩa đầy đủ xem file SQL.

```mermaid
erDiagram
    users ||--o{ conversations : "sở hữu"
    users ||--o{ documents : "user_id (SET NULL)"
    users ||--o{ flashcard_decks : "sở hữu"
    users ||--o{ flashcards : "sở hữu"
    users ||--o{ review_logs : "ôn tập"
    users ||--o{ vocab_generation_usage : "hạn mức/ngày"
    users ||--o{ flashcard_game_sessions : "chơi"

    documents ||--o{ document_parents : "chứa"
    documents ||--o{ document_chunks : "chứa"
    document_parents ||--o{ document_chunks : "parent_id"

    conversations ||--o{ messages : "chứa"

    flashcard_decks ||--o{ flashcards : "chứa"
    flashcard_decks ||--o{ flashcard_decks : "origin_deck_id (bản sao của bộ hệ thống)"
    flashcard_decks ||--o{ flashcard_game_sessions : "deck_id (SET NULL)"
    flashcards ||--o{ review_logs : "card_id"

    users {
        uuid id PK
        text email UK
        text student_code UK
        text role "student|public|admin"
        text password_hash
        int token_version
        jsonb settings
    }
    documents {
        uuid id PK
        text title
        text source_url UK
        text content_hash
        int chunk_count "số child chunk"
    }
    document_parents {
        uuid id PK
        uuid document_id FK
        int parent_index
        text header_path
        text content
    }
    document_chunks {
        uuid id PK
        uuid document_id FK
        uuid parent_id FK
        int chunk_index
        text content
        text injected_content
        vector_768 embedding
        tsvector fts_tokens "sinh tự động, unaccent"
        jsonb metadata
    }
    semantic_cache {
        uuid id PK
        text canonical_query
        vector_768 query_embedding
        text cached_answer
        float retrieval_score
        int hit_count
        timestamptz expires_at
    }
    conversations {
        uuid id PK
        uuid user_id FK
        text title
    }
    messages {
        uuid id PK
        uuid conversation_id FK
        text role "user|assistant"
        text content
        uuid_array retrieved_chunk_ids
        text feedback "like|dislike|none"
        int latency_ms
        int prompt_tokens
        int completion_tokens
        vector_768 embedding "chỉ tin nhắn user"
    }
    flashcard_decks {
        uuid id PK
        uuid user_id FK "NULL nếu là bộ hệ thống"
        text lang_code
        bool is_system
        text status "draft|published|archived"
        text slug
        uuid origin_deck_id FK
        bool lang_confirmed
        bool is_default
    }
    flashcards {
        uuid id PK
        uuid deck_id FK
        uuid user_id FK
        text term
        text definition
        text audio_url
        int state "0 New..3 Relearning"
        float stability
        float difficulty
        timestamptz due
        text source
        text target_lang
    }
    review_logs {
        uuid id PK
        uuid card_id FK
        uuid user_id FK
        int grade "1..4"
        timestamptz reviewed_at
    }
    vocab_generation_usage {
        uuid user_id PK
        date usage_date PK
        int used
    }
    flashcard_game_sessions {
        uuid id PK
        uuid user_id FK
        uuid deck_id FK
        text game "match|speed|builder|shooter"
        text mode "relax|challenge"
        text client_request_id
        int score
        int xp
    }
    domain_dictionaries {
        uuid id PK
        text domain
        text word
        text translation
    }
```

`domain_dictionaries` có ràng buộc `UNIQUE(domain, word)` và không có khóa ngoại tới các bảng khác.

## 5. Chỉ mục và hàm RPC đáng chú ý

### 5.1. Chỉ mục phục vụ tìm kiếm

| Chỉ mục | Bảng/cột | Mục đích |
|---|---|---|
| `idx_document_chunks_embedding` (HNSW, cosine) | `document_chunks.embedding` | Tìm kiếm vector (dense retrieval) |
| `idx_document_chunks_fts` (GIN) | `document_chunks.fts_tokens` | Tìm kiếm toàn văn (sparse retrieval) |
| `idx_document_chunks_metadata` (GIN) | `document_chunks.metadata` | Truy vấn theo metadata JSONB |
| `idx_semantic_cache_embedding` (HNSW, cosine) | `semantic_cache.query_embedding` | Tra cứu semantic cache |
| `uq_flashcard_decks_user_origin` (UNIQUE một phần) | `flashcard_decks(user_id, origin_deck_id)` | Clone bộ hệ thống idempotent |
| `uq_flashcard_decks_system_slug` (UNIQUE một phần) | `flashcard_decks(slug) WHERE is_system` | Nạp lại bộ hệ thống không trùng |
| `uq_flashcard_decks_user_lang_default` (UNIQUE một phần) | `flashcard_decks(user_id, lang_code) WHERE is_default` | Mỗi người tối đa một sổ mặc định mỗi ngôn ngữ |
| `uq_game_sessions_user_request` (UNIQUE) | `flashcard_game_sessions(user_id, client_request_id)` | Chống ghi trùng ván chơi |

Cột `fts_tokens` là `TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', immutable_unaccent(COALESCE(injected_content, content)))) STORED`: bỏ dấu tiếng Việt rồi tách từ theo cấu hình `simple`.

### 5.2. Hàm RPC

| Hàm | Định nghĩa | Dùng bởi | Ghi chú |
|---|---|---|---|
| `match_chunks_hybrid_rrf(query_text, query_embedding VECTOR(768), match_count=15, rrf_k=60)` | `schema_complete.sql` (= `schema_v3`, thay thế bản trong `schema_v2`) | chatbot (`rag_service.py`) | Hợp nhất kết quả vector và toàn văn bằng **Reciprocal Rank Fusion** (xem bên dưới). Trả thêm `parent_id`, `parent_content`. |
| `match_semantic_cache(query_vec, match_threshold=0.95)` | `schema_v2`, `schema_complete.sql` | chatbot | Trả **tối đa 1** dòng chưa hết hạn có cosine similarity ≥ ngưỡng. |
| `match_past_messages(query_vec, match_threshold=0.8, match_count=3, p_session_id TEXT)` | `schema_complete.sql` | chatbot (`retrieve_past_memory`) | Trả `id, role, content, similarity` của tin nhắn **cùng phiên** có `messages.embedding` gần `query_vec` (cosine ≥ ngưỡng). **Ngữ nghĩa này được suy ra từ cách mã gọi, cần xác nhận.** `p_session_id` không đúng dạng UUID thì không khớp phiên nào (trả rỗng). |

Cách hoạt động của `match_chunks_hybrid_rrf` (bản v3):

1. `vector_search`: top `max(2·match_count, 60)` chunk theo khoảng cách cosine `embedding <=> query_embedding`, đánh hạng bằng `ROW_NUMBER()`.
2. `keyword_search`: các chunk khớp `fts_tokens @@ websearch_to_tsquery('simple', unaccent(query_text))`, xếp hạng theo `ts_rank_cd`, cũng giới hạn `max(2·match_count, 60)`.
3. `rrf_fusion`: `FULL OUTER JOIN` hai danh sách, điểm `RRF = 1/(rrf_k + vector_rank) + 1/(rrf_k + keyword_rank)` (thiếu một phía thì phần đó bằng 0).
4. Nối `document_parents` (qua `COALESCE(p.content, c.content)` làm `parent_content`) và `documents` (lấy `source_url`), sắp xếp theo điểm RRF giảm dần, lấy `match_count`.

> Điểm xếp hạng toàn văn ở đây là `ts_rank_cd` của PostgreSQL trên `tsvector`, **không phải BM25 chuẩn** (một số comment trong SQL gọi là "BM25"). Khi trình bày trong báo cáo nên dùng tên "Full-Text Search (ts_rank_cd)".

Mã chatbot đọc cột `parent_content` của kết quả RPC, nên cần bản v3 của hàm để có hành vi Small-to-Big đầy đủ (chi tiết ở README của chatbot).

### 5.3. Trigger

`update_modified_column()` cập nhật `updated_at` trước mỗi `UPDATE` cho `users`, `documents`, `conversations`, `flashcard_decks`.

## 6. Đối tượng DB mà code cần nhưng trước đây chưa có SQL

Ba đối tượng đầu **đã được định nghĩa trong [schema_complete.sql](schema_complete.sql)**; bảng dưới giữ lại để biết hệ quả khi DB chưa chạy file đó.

| Đối tượng | Nơi code dùng | Hệ quả khi thiếu |
|---|---|---|
| RPC `match_past_messages(query_vec, match_threshold, match_count, p_session_id)` | [rag_service.py](../services/academic_chatbot_service/app/services/rag_service.py) (`retrieve_past_memory`) | Hàm bắt mọi lỗi và trả danh sách rỗng, nên "bộ nhớ dài hạn từ lịch sử chat" **không có tác dụng** nhưng không báo lỗi lên người dùng. |
| Cột `messages.embedding` | [chat_service.py](../services/academic_chatbot_service/app/services/chat_service.py) (`update_message_embedding_in_db`) | Lệnh cập nhật lỗi và chỉ được ghi log. |
| Cột `documents.chunk_count` | [supabase_embedder.py](../services/academic_chatbot_service/app/data_ingestion/embedders/supabase_embedder.py) (ghi khi `upsert`), [admin_ingest.py](../services/academic_chatbot_service/app/routers/admin_ingest.py) (đọc, sắp xếp) | `schema_v2` không định nghĩa cột này; nếu DB chưa có thì `upsert` documents của pipeline nạp sẽ lỗi. |
| Endpoint ghi `messages.feedback` / `feedback_comment` | Frontend gọi `POST /api/chat/messages/{id}/feedback`; cột có trong `schema_complete.sql` | Backend chatbot **không có** route này. |

Hai mục đầu liên quan đến chức năng "hybrid memory". `match_past_messages` do tài liệu này suy ra từ mã gọi nên cần đối chiếu với kỳ vọng của người phát triển trước khi coi là hành vi chính thức; chỉ **user message** được ghi embedding (bởi tác vụ nền), tin nhắn của trợ lý thì không. Endpoint ghi feedback vẫn là thiếu sót của backend, không phải của SQL.

## 7. Truy vấn kiểm tra nhanh

```sql
-- Mọi bảng public phải bật RLS:
SELECT relname, relrowsecurity FROM pg_class
WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' ORDER BY relname;

-- Dạng hàm RPC đang chạy có trả parent_content không (bản v3):
SELECT pg_get_function_result('match_chunks_hybrid_rrf'::regproc);
```
