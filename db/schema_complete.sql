-- ====================================================================================
-- SCHEMA HOÀN CHỈNH — IUH Academic Counseling Chatbot
-- Gộp: schema_v2_hybrid_rag.sql + schema_v3_parent_child_rag.sql + migrations/002–007
--      + các đối tượng mà mã nguồn đang dùng nhưng trước đây chưa có SQL
--        (RPC match_past_messages, cột messages.embedding, cột documents.chunk_count).
--
-- CÁCH DÙNG (Supabase → SQL Editor, chạy cả file):
--   * Chạy được trên DB MỚI và trên DB ĐÃ CÓ (kể cả bản cũ chỉ có các bảng v1 và RLS đang tắt).
--   * KHÔNG xóa bảng/dữ liệu: chỉ CREATE ... IF NOT EXISTS, ADD COLUMN IF NOT EXISTS,
--     CREATE OR REPLACE FUNCTION. Chạy lại nhiều lần vẫn an toàn (idempotent).
--   * Hàm match_chunks_hybrid_rrf được DROP rồi tạo lại (đổi kiểu trả về so với v2); không mất dữ liệu.
--
-- BẢO MẬT (khác bản cũ có "DISABLE ROW LEVEL SECURITY" + "GRANT ALL ... TO anon"):
--   RLS được BẬT cho mọi bảng và KHÔNG có policy; anon/authenticated bị thu quyền. Chỉ khóa
--   service-role (SUPABASE_SERVICE_ROLE_KEY) của các microservice truy cập được. Hãy chắc chắn
--   .env đã có SUPABASE_SERVICE_ROLE_KEY và các service đã được build/khởi động lại với khóa đó
--   TRƯỚC khi chạy file này; nếu không, ứng dụng sẽ báo lỗi quyền.
--
-- PHẠM VI: 4 service đang chạy (auth, academic-chatbot, realtime-translation, flashcard).
--   Các bảng của phân hệ dịch tài liệu (document_translations, doc_vectors, hàm match_doc_vectors)
--   KHÔNG nằm trong file này. Nếu DB của bạn đã có chúng thì chúng được giữ nguyên (không bị xóa,
--   chỉ bị áp RLS/thu quyền anon như mọi bảng khác ở mục 9).
--
-- GIẢ ĐỊNH CẦN XÁC NHẬN: RPC match_past_messages được suy ra từ cách mã gọi
--   (rag_service.retrieve_past_memory) — tìm tin nhắn cùng phiên có embedding gần câu hỏi hiện tại.
--   Xem chú thích ở mục 6.3.
-- ====================================================================================


-- ====================================================================================
-- 1. EXTENSION VÀ HÀM TIỆN ÍCH
-- ====================================================================================
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- unaccent IMMUTABLE để dùng được trong cột sinh tự động (GENERATED ... STORED)
CREATE OR REPLACE FUNCTION immutable_unaccent(text)
RETURNS text AS $$
  SELECT public.unaccent('public.unaccent', $1);
$$ LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT;

CREATE OR REPLACE FUNCTION update_modified_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- ====================================================================================
-- 2. BẢNG (CREATE TABLE IF NOT EXISTS — đầy đủ cột của phiên bản hiện hành)
-- ====================================================================================

-- ---- 2.1. auth-service ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name VARCHAR(255),
    email VARCHAR(255) UNIQUE NOT NULL,
    student_code VARCHAR(50) UNIQUE DEFAULT NULL,   -- MSSV, suy ra từ email <8 chữ số>@student.iuh.edu.vn
    department VARCHAR(150) DEFAULT NULL,
    major VARCHAR(150) DEFAULT NULL,
    phone_number VARCHAR(20) DEFAULT NULL,
    password_hash VARCHAR(255),                     -- bcrypt
    google_id VARCHAR(255) UNIQUE,                  -- chưa có luồng đăng nhập Google
    avatar_url TEXT,
    role VARCHAR(50) DEFAULT 'student',             -- 'student' | 'public' | 'admin'
    settings JSONB DEFAULT '{"theme": "light", "language": "vi"}'::jsonb,
    token_version INTEGER NOT NULL DEFAULT 0,       -- tăng để thu hồi mọi token đã cấp
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Chưa có mã nào sử dụng bảng này (dành cho tính năng quên mật khẩu)
CREATE TABLE IF NOT EXISTS password_resets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL,
    otp_code VARCHAR(10) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    is_used BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ---- 2.2. academic-chatbot-service: kho tri thức ----------------------------------
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    source_url TEXT UNIQUE,                         -- khóa upsert của pipeline nạp (on_conflict=source_url)
    breadcrumbs TEXT,
    content_hash VARCHAR(255),
    chunk_count INTEGER DEFAULT 0,                  -- số child chunk; pipeline nạp ghi, API /admin/ingest/documents đọc
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Parent (Small-to-Big): nguyên mục/điều khoản đưa cho LLM đọc
CREATE TABLE IF NOT EXISTS document_parents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    parent_index INTEGER DEFAULT 0,
    header_path TEXT,                               -- vd "Chương II > Điều 8. Mức học bổng"
    content TEXT NOT NULL,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Child: đoạn nhỏ để tìm kiếm (vector 768d bkai-foundation-models/vietnamese-bi-encoder + full-text)
CREATE TABLE IF NOT EXISTS document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    parent_id UUID REFERENCES document_parents(id) ON DELETE CASCADE,
    chunk_index INTEGER DEFAULT 0,
    content TEXT NOT NULL,
    injected_content TEXT,                          -- nội dung kèm breadcrumbs/mục, là thứ được embed
    metadata JSONB,
    embedding VECTOR(768),
    fts_tokens TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('simple', immutable_unaccent(COALESCE(injected_content, content)))
    ) STORED,
    tokens_count INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS semantic_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_query TEXT NOT NULL,
    query_embedding VECTOR(768) NOT NULL,
    cached_answer TEXT NOT NULL,
    retrieval_score DOUBLE PRECISION,
    hit_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- ---- 2.3. academic-chatbot-service: hội thoại -------------------------------------
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) DEFAULT 'Cuộc trò chuyện mới',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    retrieved_chunk_ids UUID[],
    feedback VARCHAR(20) CHECK (feedback IN ('like', 'dislike', 'none')) DEFAULT 'none',
    feedback_comment TEXT,
    latency_ms INTEGER,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    embedding VECTOR(768),                          -- embedding câu hỏi người dùng (bộ nhớ dài hạn); ghi nền bởi chatbot
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ---- 2.4. flashcard-service -------------------------------------------------------
CREATE TABLE IF NOT EXISTS flashcard_decks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,   -- NULL với bộ từ hệ thống
    lang_code VARCHAR(10) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    icon_flag VARCHAR(10) DEFAULT '🌐',
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(12) NOT NULL DEFAULT 'published' CHECK (status IN ('draft', 'published', 'archived')),
    category VARCHAR(40),
    level VARCHAR(8),                                      -- CEFR 'A1'..'C2'
    slug VARCHAR(80),
    origin_deck_id UUID REFERENCES flashcard_decks(id) ON DELETE SET NULL,
    lang_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS flashcards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    deck_id UUID REFERENCES flashcard_decks(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    term VARCHAR(500) NOT NULL,
    definition TEXT NOT NULL,
    example TEXT,
    part_of_speech VARCHAR(50),
    phonetic VARCHAR(255),
    audio_url TEXT,
    lang_code VARCHAR(10) DEFAULT 'en',
    example_translation TEXT,
    level VARCHAR(8),
    source VARCHAR(16),                                    -- manual|import|doc|translation|ai_topic|ai_text|ai_image|curated
    target_lang VARCHAR(10),                               -- ngôn ngữ giải nghĩa ('vi'); NULL = chưa xác định
    -- Trạng thái FSRS
    state INT DEFAULT 0,                                   -- 0 New, 1 Learning, 2 Review, 3 Relearning
    reps INT DEFAULT 0,
    lapses INT DEFAULT 0,
    stability DOUBLE PRECISION DEFAULT 0.0,
    difficulty DOUBLE PRECISION DEFAULT 0.0,
    elapsed_days INT DEFAULT 0,
    scheduled_days INT DEFAULT 0,
    last_review TIMESTAMP WITH TIME ZONE,
    due TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS review_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    card_id UUID REFERENCES flashcards(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    grade INT NOT NULL,                                    -- 1 Again, 2 Hard, 3 Good, 4 Easy
    state INT DEFAULT 0,
    stability DOUBLE PRECISION,
    difficulty DOUBLE PRECISION,
    elapsed_days INT DEFAULT 0,
    scheduled_days INT DEFAULT 0,
    duration_ms INT,
    reviewed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Hạn mức sinh từ vựng bằng AI mỗi ngày (ngày theo giờ Việt Nam, UTC+7)
CREATE TABLE IF NOT EXISTS vocab_generation_usage (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    usage_date DATE NOT NULL,
    used INT NOT NULL DEFAULT 0 CHECK (used >= 0),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, usage_date)
);

-- Mỗi dòng là MỘT ván trò chơi đã kết thúc (điểm/sao/XP do máy chủ tính)
CREATE TABLE IF NOT EXISTS flashcard_game_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    deck_id UUID REFERENCES flashcard_decks(id) ON DELETE SET NULL,
    lang_code VARCHAR(10) NOT NULL,
    game VARCHAR(16) NOT NULL CHECK (game IN ('match', 'speed', 'builder', 'shooter')),
    mode VARCHAR(16) NOT NULL CHECK (mode IN ('relax', 'challenge')),
    client_request_id VARCHAR(64) NOT NULL,
    total INT NOT NULL CHECK (total >= 0),
    correct INT NOT NULL CHECK (correct >= 0),
    mistakes INT NOT NULL DEFAULT 0 CHECK (mistakes >= 0),
    hints INT NOT NULL DEFAULT 0 CHECK (hints >= 0),
    best_combo INT NOT NULL DEFAULT 0 CHECK (best_combo >= 0),
    duration_ms INT NOT NULL DEFAULT 0 CHECK (duration_ms >= 0),
    score INT NOT NULL DEFAULT 0 CHECK (score >= 0),
    stars SMALLINT NOT NULL DEFAULT 0 CHECK (stars BETWEEN 0 AND 3),
    xp INT NOT NULL DEFAULT 0 CHECK (xp >= 0),
    applied_review BOOLEAN NOT NULL DEFAULT FALSE,
    reviewed_count INT NOT NULL DEFAULT 0 CHECK (reviewed_count >= 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---- 2.5. realtime-translation-service ------------------------------------------
CREATE TABLE IF NOT EXISTS domain_dictionaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    domain VARCHAR(255) NOT NULL,
    word VARCHAR(500) NOT NULL,
    translation TEXT NOT NULL,
    phonetic VARCHAR(255),
    pos VARCHAR(100),
    audio_url TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(domain, word)
);


-- ====================================================================================
-- 3. NÂNG CẤP DB ĐÃ CÓ: thêm cột còn thiếu (no-op trên DB mới)
--    Tương ứng migration 002, 003, 004, 005, schema_v3 và các cột bổ sung ở mục 2.
-- ====================================================================================
ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0;            -- 002

ALTER TABLE documents ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0;
ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS parent_id UUID REFERENCES document_parents(id) ON DELETE CASCADE;  -- v3
ALTER TABLE messages ADD COLUMN IF NOT EXISTS embedding VECTOR(768);

ALTER TABLE flashcards ADD COLUMN IF NOT EXISTS example_translation TEXT;                        -- 003
ALTER TABLE flashcards ADD COLUMN IF NOT EXISTS level VARCHAR(8);
ALTER TABLE flashcards ADD COLUMN IF NOT EXISTS source VARCHAR(16);
ALTER TABLE flashcards ADD COLUMN IF NOT EXISTS target_lang VARCHAR(10);                         -- 005

ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS is_system BOOLEAN NOT NULL DEFAULT FALSE;   -- 004
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS status VARCHAR(12) NOT NULL DEFAULT 'published'
    CHECK (status IN ('draft', 'published', 'archived'));
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS category VARCHAR(40);
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS level VARCHAR(8);
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS slug VARCHAR(80);
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS origin_deck_id UUID REFERENCES flashcard_decks(id) ON DELETE SET NULL;
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS lang_confirmed BOOLEAN NOT NULL DEFAULT FALSE;  -- 005
ALTER TABLE flashcard_decks ADD COLUMN IF NOT EXISTS is_default BOOLEAN NOT NULL DEFAULT FALSE;

-- 007: ràng buộc game cho phép thêm 'shooter' (DROP + ADD để đúng cả khi bảng được tạo từ 006)
ALTER TABLE flashcard_game_sessions DROP CONSTRAINT IF EXISTS flashcard_game_sessions_game_check;
ALTER TABLE flashcard_game_sessions
    ADD CONSTRAINT flashcard_game_sessions_game_check CHECK (game IN ('match', 'speed', 'builder', 'shooter'));


-- ====================================================================================
-- 4. TRIGGER updated_at
-- ====================================================================================
DROP TRIGGER IF EXISTS update_users_modtime ON users;
CREATE TRIGGER update_users_modtime BEFORE UPDATE ON users FOR EACH ROW EXECUTE PROCEDURE update_modified_column();
DROP TRIGGER IF EXISTS update_documents_modtime ON documents;
CREATE TRIGGER update_documents_modtime BEFORE UPDATE ON documents FOR EACH ROW EXECUTE PROCEDURE update_modified_column();
DROP TRIGGER IF EXISTS update_conversations_modtime ON conversations;
CREATE TRIGGER update_conversations_modtime BEFORE UPDATE ON conversations FOR EACH ROW EXECUTE PROCEDURE update_modified_column();
DROP TRIGGER IF EXISTS update_flashcard_decks_modtime ON flashcard_decks;
CREATE TRIGGER update_flashcard_decks_modtime BEFORE UPDATE ON flashcard_decks FOR EACH ROW EXECUTE PROCEDURE update_modified_column();


-- ====================================================================================
-- 5. CHỈ MỤC
-- ====================================================================================
-- B-Tree / khóa ngoại
CREATE INDEX IF NOT EXISTS idx_users_student_code ON users(student_code);
CREATE INDEX IF NOT EXISTS idx_password_resets_email_otp ON password_resets(email, otp_code);
CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_document_parents_doc_id ON document_parents(document_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_doc_id ON document_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_parent_id ON document_chunks(parent_id);
CREATE INDEX IF NOT EXISTS idx_semantic_cache_expires_at ON semantic_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_conv_id ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_flashcard_decks_user_id ON flashcard_decks(user_id);
CREATE INDEX IF NOT EXISTS idx_flashcard_decks_user_lang ON flashcard_decks(user_id, lang_code);
CREATE INDEX IF NOT EXISTS idx_flashcard_decks_catalog ON flashcard_decks(category, level) WHERE is_system AND status = 'published';
CREATE INDEX IF NOT EXISTS idx_flashcards_user_id ON flashcards(user_id);
CREATE INDEX IF NOT EXISTS idx_flashcards_deck_id ON flashcards(deck_id);
CREATE INDEX IF NOT EXISTS idx_flashcards_due ON flashcards(due);
CREATE INDEX IF NOT EXISTS idx_flashcards_state ON flashcards(state);
CREATE INDEX IF NOT EXISTS idx_review_logs_card_id ON review_logs(card_id);
CREATE INDEX IF NOT EXISTS idx_review_logs_user_id ON review_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_game_sessions_user_game ON flashcard_game_sessions(user_id, game, mode, score DESC);
CREATE INDEX IF NOT EXISTS idx_game_sessions_user_created ON flashcard_game_sessions(user_id, created_at DESC);

-- UNIQUE (một phần) bảo đảm idempotent
CREATE UNIQUE INDEX IF NOT EXISTS uq_flashcard_decks_user_origin ON flashcard_decks(user_id, origin_deck_id) WHERE origin_deck_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_flashcard_decks_system_slug ON flashcard_decks(slug) WHERE is_system;
CREATE UNIQUE INDEX IF NOT EXISTS uq_flashcard_decks_user_lang_default ON flashcard_decks(user_id, lang_code) WHERE is_default;
CREATE UNIQUE INDEX IF NOT EXISTS uq_game_sessions_user_request ON flashcard_game_sessions(user_id, client_request_id);

-- GIN: full-text và metadata
CREATE INDEX IF NOT EXISTS idx_document_chunks_metadata ON document_chunks USING GIN (metadata);
CREATE INDEX IF NOT EXISTS idx_document_chunks_fts ON document_chunks USING GIN (fts_tokens);

-- HNSW (cosine) cho vector 768 chiều
CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding ON document_chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS idx_semantic_cache_embedding ON semantic_cache
    USING hnsw (query_embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
-- Không tạo HNSW cho messages.embedding: match_past_messages luôn lọc theo một phiên
-- (idx_messages_conv_id) nên quét tuần tự trong phiên là đủ.


-- ====================================================================================
-- 6. HÀM RPC
-- ====================================================================================

-- ---- 6.1. Hybrid Search RRF (bản v3: trả cả nội dung Parent) -----------------------
-- Kiểu trả về khác bản v2 nên phải DROP trước.
DROP FUNCTION IF EXISTS match_chunks_hybrid_rrf(text, vector, integer, integer);

CREATE OR REPLACE FUNCTION match_chunks_hybrid_rrf(
    query_text TEXT,
    query_embedding VECTOR(768),
    match_count INTEGER DEFAULT 15,
    rrf_k INTEGER DEFAULT 60
)
RETURNS TABLE (
    id UUID,
    document_id UUID,
    parent_id UUID,
    content TEXT,                                   -- nội dung child (dùng để rerank)
    parent_content TEXT,                            -- nội dung parent (đưa cho LLM)
    injected_content TEXT,
    metadata JSONB,
    source_url TEXT,
    rrf_score DOUBLE PRECISION,
    chunk_index INTEGER
)
LANGUAGE sql
AS $$
WITH vector_search AS (
    SELECT
        c.id,
        ROW_NUMBER() OVER (ORDER BY c.embedding <=> query_embedding ASC) AS vector_rank
    FROM document_chunks c
    ORDER BY c.embedding <=> query_embedding ASC
    LIMIT GREATEST(match_count * 2, 60)
),
keyword_search AS (
    SELECT
        c.id,
        ROW_NUMBER() OVER (
            ORDER BY ts_rank_cd(c.fts_tokens, websearch_to_tsquery('simple', public.unaccent(query_text))) DESC
        ) AS keyword_rank
    FROM document_chunks c
    WHERE c.fts_tokens @@ websearch_to_tsquery('simple', public.unaccent(query_text))
    LIMIT GREATEST(match_count * 2, 60)
),
rrf_fusion AS (
    SELECT
        COALESCE(v.id, k.id) AS chunk_id,
        (
            COALESCE(1.0 / (rrf_k + v.vector_rank), 0.0) +
            COALESCE(1.0 / (rrf_k + k.keyword_rank), 0.0)
        ) AS rrf_score
    FROM vector_search v
    FULL OUTER JOIN keyword_search k ON v.id = k.id
)
SELECT
    c.id,
    c.document_id,
    c.parent_id,
    c.content,
    COALESCE(p.content, c.content) AS parent_content,
    c.injected_content,
    c.metadata,
    d.source_url,
    f.rrf_score,
    c.chunk_index
FROM rrf_fusion f
JOIN document_chunks c ON c.id = f.chunk_id
LEFT JOIN document_parents p ON c.parent_id = p.id
LEFT JOIN documents d ON c.document_id = d.id
ORDER BY f.rrf_score DESC
LIMIT match_count;
$$;

-- ---- 6.2. Semantic cache: tối đa 1 ứng viên chưa hết hạn ---------------------------
CREATE OR REPLACE FUNCTION match_semantic_cache(
    query_vec VECTOR(768),
    match_threshold FLOAT DEFAULT 0.95
)
RETURNS TABLE (
    id UUID,
    canonical_query TEXT,
    cached_answer TEXT,
    similarity FLOAT
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        c.id,
        c.canonical_query,
        c.cached_answer,
        (1 - (c.query_embedding <=> query_vec))::FLOAT AS similarity
    FROM semantic_cache c
    WHERE c.expires_at > CURRENT_TIMESTAMP
      AND (1 - (c.query_embedding <=> query_vec)) >= match_threshold
    ORDER BY c.query_embedding <=> query_vec ASC
    LIMIT 1;
END;
$$;

-- ---- 6.3. Bộ nhớ dài hạn của hội thoại (SUY RA TỪ CÁCH MÃ GỌI — cần xác nhận) ----------
-- Mã gọi (rag_service.retrieve_past_memory):
--   rpc("match_past_messages", {query_vec, match_threshold=0.8, match_count=3, p_session_id})
--   rồi dùng các trường role, content (và similarity trong log); loại bỏ dòng có content == câu hỏi hiện tại.
-- Việc mã tự loại câu hỏi hiện tại cho thấy tìm kiếm diễn ra TRONG CÙNG PHIÊN (tin nhắn hiện tại đã
-- có embedding và sẽ tự khớp với chính nó). Hàm dưới đây cài đặt đúng ngữ nghĩa đó.
-- p_session_id là TEXT vì mã có thể truyền chuỗi không phải UUID; chỉ chuỗi đúng dạng UUID mới khớp được phiên
-- (chuỗi khác trả về rỗng — mã vẫn chạy bình thường, chỉ không có "ký ức").
DROP FUNCTION IF EXISTS match_past_messages(vector, double precision, integer, text);

CREATE OR REPLACE FUNCTION match_past_messages(
    query_vec VECTOR(768),
    match_threshold DOUBLE PRECISION DEFAULT 0.8,
    match_count INTEGER DEFAULT 3,
    p_session_id TEXT DEFAULT NULL
)
RETURNS TABLE (
    id UUID,
    role TEXT,
    content TEXT,
    similarity DOUBLE PRECISION
)
LANGUAGE sql
STABLE
AS $$
SELECT
    m.id,
    m.role::TEXT,
    m.content,
    (1 - (m.embedding <=> query_vec))::DOUBLE PRECISION AS similarity
FROM messages m
WHERE m.embedding IS NOT NULL
  AND m.conversation_id = (
        CASE WHEN p_session_id ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
             THEN p_session_id::UUID
        END)
  AND (1 - (m.embedding <=> query_vec)) >= match_threshold
ORDER BY m.embedding <=> query_vec ASC
LIMIT match_count;
$$;


-- ====================================================================================
-- 7. DỮ LIỆU: backfill của migration 005 (chỉ khi nguồn gốc chắc chắn; không đổi lang_code)
-- ====================================================================================
-- Bộ hệ thống và bản sao của bộ hệ thống: ngôn ngữ đã biết chắc.
UPDATE flashcard_decks SET lang_confirmed = TRUE
 WHERE NOT lang_confirmed AND (is_system OR origin_deck_id IS NOT NULL);

-- Deck có thẻ và mọi thẻ đều do AI/curated sinh.
UPDATE flashcard_decks d SET lang_confirmed = TRUE
 WHERE NOT d.lang_confirmed
   AND EXISTS (SELECT 1 FROM flashcards c WHERE c.deck_id = d.id)
   AND NOT EXISTS (SELECT 1 FROM flashcards c WHERE c.deck_id = d.id
                    AND (c.source IS NULL OR c.source NOT IN ('ai_topic', 'ai_text', 'ai_image', 'curated')));

-- Thẻ AI/curated luôn có nghĩa tiếng Việt; thẻ khác để NULL (không đoán).
UPDATE flashcards SET target_lang = 'vi'
 WHERE target_lang IS NULL AND source IN ('ai_topic', 'ai_text', 'ai_image', 'curated');


-- ====================================================================================
-- 8. BẬT RLS (KHÔNG tạo policy) — chỉ service-role truy cập được
-- ====================================================================================
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
  END LOOP;
END $$;


-- ====================================================================================
-- 9. QUYỀN TRUY CẬP
-- ====================================================================================
REVOKE ALL ON ALL TABLES    IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES    FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM anon, authenticated;

GRANT ALL ON ALL TABLES    IN SCHEMA public TO postgres, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO postgres, service_role;
GRANT ALL ON ALL FUNCTIONS IN SCHEMA public TO postgres, service_role;


-- ====================================================================================
-- 10. KIỂM TRA SAU KHI CHẠY (chạy riêng từng câu)
-- ====================================================================================
-- (a) Mọi bảng phải có relrowsecurity = true:
--   SELECT relname, relrowsecurity FROM pg_class
--   WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' ORDER BY relname;
-- (b) anon/authenticated không còn quyền trên bảng users (kết quả rỗng là đúng):
--   SELECT grantee, privilege_type FROM information_schema.role_table_grants
--   WHERE table_schema = 'public' AND table_name = 'users' AND grantee IN ('anon', 'authenticated');
-- (c) Hàm RPC bản v3 (có cột parent_content):
--   SELECT pg_get_function_result('match_chunks_hybrid_rrf'::regproc);
-- (d) Các cột bổ sung đã có:
--   SELECT table_name, column_name FROM information_schema.columns
--   WHERE table_schema = 'public' AND (table_name, column_name) IN
--     (('users','token_version'), ('documents','chunk_count'), ('messages','embedding'),
--      ('document_chunks','parent_id'), ('flashcard_decks','is_default'), ('flashcards','target_lang'));
-- (e) Từ máy bất kỳ, gọi PostgREST bằng khóa anon phải trả mảng rỗng hoặc lỗi 401/403:
--   curl "$SUPABASE_URL/rest/v1/users?select=id&limit=1" -H "apikey: $SUPABASE_KEY"
