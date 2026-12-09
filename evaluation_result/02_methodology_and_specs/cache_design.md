# Giao Thức Thiết Kế Benchmark Two-Stage Semantic Cache & DDL Cách Ly (`cache_design.md`)

- **Phiên bản:** `1.0.0 (H6 Pre-Registration)`
- **Ngày khóa thiết kế:** `2026-11-07T08:50:00+07:00`
- **Trạng thái:** THIẾT KẾ TIỀN ĐĂNG KÝ & DDL CÁCH LY (CHƯA CHẠY; CHỈ CHẠY SAU PHASE G)
- **Nguyên tắc bất biến:**
  1. **Không gọi Gemini trước khi xong Phase G:** Khâu sinh & xác minh paraphrase câu hỏi dương tính ($\le 150$ lời gọi `gemini-3.5-flash-lite`) **CHỈ được thực thi SAU KHI hoàn tất Phase G**.
  2. **Cách ly tuyệt đối với Production:** Toàn bộ thử nghiệm đọc/ghi L2 qua bảng bản sao `public.semantic_cache_eval` và RPC `public.match_semantic_cache_eval`, khóa L1 dùng tiền tố `semantic_cache_eval:*`. **Tuyệt đối không ghi/xóa trên bảng thật `public.semantic_cache`** và **không sửa bất kỳ file nào trong `services/`**.
  3. **Bắt buộc Redis thật:** Kiểm tra `INFO server` (`redis_version`) trước khi đo; **ABORT ngay lập tức** nếu phát hiện `fakeredis`, mock client, hoặc mất kết nối.

---

## 1. Thiết Kế Tập Cặp Truy Vấn Benchmark (`N = 225` Cặp Ngữ Nghĩa + `75` Truy Vấn L1 Exact)

Nguồn hạt giống (Seed Queries) được lấy từ các mẫu câu hỏi học vụ đã duyệt trong `evaluation/data/eval_set_final.jsonl` (ưu tiên `POLICY_FACTOID`, `ARITHMETIC`, `MULTI_PART`), chọn **$75$ mẫu hạt giống** phân bố trên **$K_{\text{ci}} \ge 55$ cụm `cluster_ci_id` độc lập**.

### A. Cặp Dương Tính (`Positive Paraphrase Pairs` — $n_{\text{pos}} = 75$ cặp, $\le 150$ lời gọi Gemini SAU Phase G)
1. **Bước 1 – Sinh diễn đạt lại (`75` lời gọi `gemini-3.5-flash-lite`):**
   - Với mỗi câu hỏi gốc $q_i$ trong 75 mẫu hạt giống, gọi `gemini-3.5-flash-lite` tạo 1 câu hỏi diễn đạt lại $q_i^+$ theo văn phong sinh viên hỏi tự nhiên (thay đổi cấu trúc câu/từ đồng nghĩa nhưng giữ nguyên 100% ý định tra cứu học vụ).
2. **Bước 2 – Kiểm tra tất định số & phạm vi (`Deterministic Number & Scope Check` — 0 lời gọi LLM):**
   - Đối chiếu tập số học (`extract_numbers`), mã học phần, khóa tuyển (`K17`, `K18`, `K19`...), hệ đào tạo (`đại trà`, `chất lượng cao`, `liên thông`, `tín chỉ`), và các token cấu trúc bằng hàm `verify_structural_token_conflict(q_i, q_i^+)`.
   - Mọi cặp có `has_conflict == True` hoặc lệch tập số bị loại/chỉnh tự động ngay lập tức.
3. **Bước 3 – LLM Xác minh tương đương yêu cầu (`75` lời gọi `gemini-3.5-flash-lite`):**
   - Gọi 1 lượt kiểm định độc lập xác nhận $q_i$ và $q_i^+$ có cùng yêu cầu học vụ và dùng chung một đáp án chính xác hay không (`SAME_INTENT` vs `DIFFERENT_INTENT`).
   - **Tổng ngân sách Gemini:** $75 \text{ (sinh)} + 75 \text{ (xác minh)} = \mathbf{150\text{ lời gọi}}$ ($\le 150$ lời gọi theo quy định), chỉ chạy sau Phase G.
4. **Bước 4 – Người dùng Spot-Check (`40` cặp):**
   - Thay vì phải duyệt thủ công toàn bộ, người dùng chỉ cần **spot-check ngẫu nhiên 40/75 cặp dương tính** trong file CSV xuất ra (`evaluation/data/cache_pairs_v3_spotcheck.csv`). Nếu tỷ lệ đồng thuận trên 40 cặp đạt $\ge 95\%$ ($\ge 38/40$), toàn bộ 75 cặp dương tính được khóa chính thức.

### B. Cặp Âm Tính Khó Tất Định (`Deterministic Hard Negatives` — $n_{\text{neg}} = 150$ cặp, 0 lời gọi LLM)
Được khởi tạo 100% bằng thuật toán tất định (không tốn quota LLM):
1. **Nhóm HN-1 – Đổi Số / Khóa / Thực Thể (`Entity / Number / Cohort Shift`, $n_{\text{HN1}} = 75$ cặp):**
   - Từ chính câu hỏi hạt giống $q_i$, biến đổi tất định 1 tham số quyết định: đổi khóa (`K18` $\rightarrow$ `K19`), đổi số tín chỉ/điểm (`GPA 3.2` $\rightarrow$ `GPA 2.5`, `IELTS 5.5` $\rightarrow$ `IELTS 6.5`), đổi hệ/bậc (`Đại học chính quy` $\rightarrow$ `Vừa làm vừa học` / `Thạc sĩ`), hoặc thêm/bỏ từ phủ định (`được miễn` $\rightarrow$ `không được miễn`).
   - Đặc tính: Độ tương đồng từ vựng & Bi-Encoder rất cao ($\cos \in [0.82, 0.97]$), nhưng đáp án áp dụng thực tế hoàn toàn khác nhau.
2. **Nhóm HN-2 – Cùng Chủ Đề Khác Văn Bản Cha (`Same-Topic Different-Parent`, $n_{\text{HN2}} = 75$ cặp):**
   - Ghép cặp $(q_i, q_j)$ từ hai mẫu đã duyệt trong `eval_set_final.jsonl` có **cùng `topic_tag`** (ví dụ cùng chủ đề `procedure`, `tuition_scholarship`, `grading_exam`) nhưng **thuộc hai cụm văn bản cha hoàn toàn rời nhau** (`ground_truth_parent_ids` giao bằng $\emptyset$ và `cluster_ci_id` khác nhau).
   - Đặc tính: Kiểm định khả năng phân biệt ngữ nghĩa của tầng Cross-Encoder Reranker khi không có xung đột số học bề mặt.

### C. Nguồn Đáp Án Cache (`Seeded Cache Entries` từ Run `full_iuh`)
- Toàn bộ 75 mục hạt giống nạp vào `semantic_cache_eval` (L2) và Redis (`semantic_cache_eval:<normalized_key>`, L1) lấy trực tiếp từ kết quả chạy thật của cấu hình **`full_iuh`** trong Phase G (`evaluation/runs/eval_set_final/full_iuh/<sample_id>.json`):
  - `canonical_query`: trường `rewritten_query` (hoặc `question` gốc nếu không qua rewriter).
  - `cached_answer`: trường `answer_user_visible` thật của `full_iuh`.
  - `query_embedding`: vector 768 chiều từ model embedding nội bộ `keepitreal/vietnamese-sbert` (hoặc `bge-m3` / model cấu hình trong `rag_service`).

---

## 2. Quét Ngưỡng $\tau$, Bật/Tắt Structural Guard & Các Chỉ Số Báo Cáo

1. **Lưới quét ngưỡng quyết định $\tau$ (`9` mốc cố định):**
   $$\tau \in \{0.50,\; 0.55,\; 0.60,\; 0.65,\; 0.70,\; 0.75,\; 0.80,\; 0.85,\; 0.92\}$$
   áp dụng trên điểm kết hợp hai tầng $S_{\text{combined}} = 0.3 \cdot S_{\text{bi-encoder}} + 0.7 \cdot S_{\text{cross-encoder}}$ (trong đó ứng viên tầng 1 lấy top-10 với `match_threshold = 0.20`).
2. **Thực nghiệm đối chứng Bật / Tắt `Structural Token Conflict Guard`:**
   - **Chế độ `Guard = ON`:** Gọi `verify_structural_token_conflict(query_text, canonical_query)` từ `app.services.rag_service` trước khi chấm Cross-Encoder; nếu phát hiện lệch số/khóa/hệ/từ phủ định thì bác bỏ ứng viên ngay lập tức.
   - **Chế độ `Guard = OFF`:** Bỏ qua kiểm tra cấu trúc, chỉ quyết định bằng $S_{\text{combined}} \ge \tau$.
3. **Hệ thống chỉ số đánh giá & Độ trễ:**
   - **Tỷ lệ Hit sai (`False Hit Rate` / `FPR` trên $n_{\text{neg}} = 150$):** $\text{FPR}(\tau) = \frac{\text{FP}(\tau)}{n_{\text{neg}}}$ (báo cáo tổng và tách riêng trên `HN-1` vs `HN-2`).
   - **Tỷ lệ Hit đúng (`True Hit Rate` / `Recall` trên $n_{\text{pos}} = 75$):** $\text{TPR}(\tau) = \frac{\text{TP}(\tau)}{n_{\text{pos}}}$.
   - **Precision, F1-Score, đường cong ROC (kèm `ROC-AUC`) và đường cong Precision-Recall (kèm `PR-AUC`)** cho cả hai chế độ `Guard = ON` và `Guard = OFF`.
   - **Phân vị độ trễ thực nghiệm (`P50` và `P95` tính bằng `ms`):**
     - **L1 Redis Hit:** truy vấn khớp chính xác key chuẩn hóa trên Redis thật (`semantic_cache_eval:<key>`).
     - **L2 Semantic Cache Hit:** truy vấn miss L1, gọi embedding + RPC `match_semantic_cache_eval` trên Supabase + Structural Guard + Cross-Encoder Reranker.
     - **Cache Miss (Full RAG Pipeline Baseline):** độ trễ đầu-cuối khi miss cả L1 và L2 (lấy từ `latency_ms` thực tế của run `full_iuh`).
4. **Cỡ mẫu tối thiểu & Khoảng tin cậy Cluster-Bootstrap 95%:**
   - **Cỡ mẫu tối thiểu bắt buộc:** $n_{\text{pos}} \ge 60$ cặp dương tính và $n_{\text{neg}} \ge 120$ cặp âm tính khó trên tối thiểu $K_{\text{ci}} \ge 50$ cụm `cluster_ci_id` (thiết kế chuẩn: $n_{\text{pos}} = 75, n_{\text{neg}} = 150, N = 225, K_{\text{ci}} \ge 55$).
   - **Khoảng tin cậy 95%:** Mọi tỷ lệ (`TPR`, `FPR`, `Precision`, `F1`) tại ngưỡng vận hành $\tau = 0.92$ (và ngưỡng tối ưu trên `CAL`) đều được tính kèm **95% Cluster-Bootstrap CI** ($B = 2,000$ lần lặp, `seed = 31`, lấy mẫu lại theo cụm `cluster_ci_id`).

---

## 3. SQL DDL Tạo Bảng & RPC Bản Sao (`semantic_cache_eval`) — Người Dùng Tự Chạy

> **LƯU Ý QUAN TRỌNG:** Các câu lệnh SQL dưới đây chỉ được **IN RA** để người dùng chạy trong Supabase SQL Editor trước khi chạy benchmark cache. Agent **TUYỆT ĐỐI KHÔNG tự thực thi** lệnh DDL lên DB.

```sql
-- ============================================================================
-- 1. TẠO BẢNG BẢN SAO CÁCH LY: public.semantic_cache_eval
--    (Khớp 100% lược đồ cột của bảng thật public.semantic_cache trong rag_service.py)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.semantic_cache_eval (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_query TEXT NOT NULL,
    query_embedding vector(768) NOT NULL,
    cached_answer TEXT NOT NULL,
    retrieval_score DOUBLE PRECISION DEFAULT 0.95,
    hit_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE DEFAULT (CURRENT_TIMESTAMP + INTERVAL '7 days')
);

-- ============================================================================
-- 2. TẠO CHỈ MỤC VECTOR HNSW TRÊN BẢNG BẢN SAO
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_semantic_cache_eval_embedding
ON public.semantic_cache_eval
USING hnsw (query_embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- ============================================================================
-- 3. TẠO RPC TRUY VẤN ỨNG VIÊN BẢN SAO: public.match_semantic_cache_eval
-- ============================================================================
CREATE OR REPLACE FUNCTION public.match_semantic_cache_eval(
    query_vec vector,
    match_threshold double precision DEFAULT 0.20,
    match_count integer DEFAULT 10
)
RETURNS TABLE(
    id uuid,
    canonical_query text,
    cached_answer text,
    retrieval_score double precision,
    similarity double precision
)
LANGUAGE plpgsql
AS $function$
BEGIN
    RETURN QUERY
    SELECT
        c.id,
        c.canonical_query,
        c.cached_answer,
        c.retrieval_score,
        (1 - (c.query_embedding <=> query_vec))::DOUBLE PRECISION AS similarity
    FROM public.semantic_cache_eval c
    WHERE c.expires_at > CURRENT_TIMESTAMP
      AND (1 - (c.query_embedding <=> query_vec)) >= match_threshold
    ORDER BY c.query_embedding <=> query_vec ASC
    LIMIT match_count;
END;
$function$;

-- ============================================================================
-- 4. TẠO RPC TĂNG BỘ ĐẾM HIT BẢN SAO: public.increment_cache_hit_eval
-- ============================================================================
CREATE OR REPLACE FUNCTION public.increment_cache_hit_eval(row_id uuid)
RETURNS void
LANGUAGE plpgsql
AS $function$
BEGIN
    UPDATE public.semantic_cache_eval
    SET hit_count = COALESCE(hit_count, 0) + 1
    WHERE id = row_id;
END;
$function$;
```

---

## 4. Điểm Chỉnh Mã Trong `evaluation/` Để Dùng Bảng Bản Sao (Không Sửa `services/`)

Để bảo đảm 100% không chạm vào `services/academic_chatbot_service/app/services/rag_service.py` và không bao giờ ghi vào `public.semantic_cache`:
1. **`evaluation/benchmarks/eval_caching.py`:**
   - Hằng số cấu hình cách ly đặt ngay đầu file:
     - `EVAL_CACHE_TABLE = "semantic_cache_eval"`
     - `EVAL_MATCH_RPC = "match_semantic_cache_eval"`
     - `EVAL_INCREMENT_RPC = "increment_cache_hit_eval"`
     - `EVAL_REDIS_PREFIX = "semantic_cache_eval:"`
   - Hàm `seed_eval_cache_from_full_iuh(supabase, redis_client, records)`:
     - Chỉ gọi `supabase.table(EVAL_CACHE_TABLE).insert(...)` và `redis_client.setex(f"{EVAL_REDIS_PREFIX}{norm_q}", 86400, payload)`.
   - Hàm `lookup_two_stage_cache_eval(query_text, query_vec, tau, guard_enabled)`:
     - Tầng L1: tra cứu `redis_client.get(f"{EVAL_REDIS_PREFIX}{norm_q}")`.
     - Tầng L2: gọi `supabase.rpc(EVAL_MATCH_RPC, {"query_vec": query_vec, "match_threshold": 0.20, "match_count": 10}).execute()`, sau đó tái sử dụng trực tiếp hàm thuần (pure function) `verify_structural_token_conflict(query_text, canonical_query)` và `get_reranker().predict(...)` từ `app.services.rag_service` để tính điểm kết hợp $0.3 \cdot S_{\text{bi}} + 0.7 \cdot S_{\text{cross}}$ cho toàn bộ 9 mốc $\tau$ trong một lần gọi RPC duy nhất.
2. **`evaluation/data_gen/build_cache_pairs.py`:**
   - Chạy sau Phase G để trích `cached_answer` từ `evaluation/runs/eval_set_final/full_iuh/*.json`, gọi $\le 150$ lời gọi `gemini-3.5-flash-lite` cho 75 cặp dương tính, sinh tất định 150 cặp hard negative (`HN-1` và `HN-2`), và xuất `evaluation/data/cache_pairs_v3_spotcheck.csv` (40 cặp để người dùng spot-check).
