#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
eval_retrieval_parent_level.py
==============================
Đánh giá truy xuất ở mức PARENT (đơn vị LLM thật sự đọc) trên dataset verified.
Không gọi LLM. Không sửa DB/RPC production (chỉ SELECT).

Cấu hình so sánh (cùng số ứng viên N, cùng truy vấn thô = câu hỏi, không rewriter):
  dense          : chỉ vector (cosine)
  fts_and        : FTS đúng như production (websearch_to_tsquery, toán tử AND)
  fts_or         : FTS biến thể OR (chỉ dùng trong nghiên cứu, KHÔNG phải production)
  hybrid_prod    : gọi thẳng RPC production match_chunks_hybrid_rrf
  hybrid_or      : RRF(dense, fts_or) cùng công thức/k với production, tính trong Python
  dense+rerank / hybrid_prod+rerank / hybrid_or+rerank : chấm lại bằng bge-reranker-v2-m3
                   với cặp (câu hỏi, title + '\\n' + nội dung chunk con) như production

Chỉ số: Hit@k, MRR@k, nDCG@k (k=1,3,5,10), bootstrap 95% CI, paired bootstrap so với cấu hình tham chiếu,
kèm tỷ lệ truy vấn có nhánh FTS_AND rỗng.

Chạy:
  python evaluation/eval_retrieval_parent_level.py --dataset evaluation/data/verified_iuh_dataset.jsonl
Biến môi trường: DATABASE_URL (chuỗi kết nối PostgreSQL, qua pooler). Cần psycopg2, numpy.
"""
import os
import sys
import json
import math
import asyncio
import argparse
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "services", "academic_chatbot_service"))
RESULTS_DIR = os.path.join(ROOT, "evaluation", "results")
KS = (1, 3, 5, 10, 30)
RRF_K = 60


# ----------------------------------------------------------------------------
# Chỉ số (thuần, có thể unit-test)
# ----------------------------------------------------------------------------
def dedupe_to_parents(ranked_items):
    """ranked_items: list[(chunk_id, parent_id)] theo thứ tự xếp hạng -> danh sách parent duy nhất."""
    seen, out = set(), []
    for cid, pid in ranked_items:
        key = pid or cid
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def per_query_metrics(ranked_parents, gold, ks=KS):
    gold = set(gold)
    res = {}
    for k in ks:
        top = ranked_parents[:k]
        hit = 1.0 if any(p in gold for p in top) else 0.0
        mrr = 0.0
        for i, p in enumerate(top, 1):
            if p in gold:
                mrr = 1.0 / i
                break
        dcg = sum(1.0 / math.log2(i + 1) for i, p in enumerate(top, 1) if p in gold)
        ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(gold), k) + 1))
        recall = len(set(top) & gold) / len(gold) if gold else 0.0
        all_hit = 1.0 if (gold and gold.issubset(set(top))) else 0.0
        res[f"hit@{k}"] = hit
        res[f"mrr@{k}"] = mrr
        res[f"ndcg@{k}"] = dcg / ideal if ideal > 0 else 0.0
        res[f"recall@{k}"] = recall
        res[f"all_hit@{k}"] = all_hit
    return res


def rrf_fuse(dense_ids, fts_ids, k=RRF_K):
    """Cùng công thức với match_chunks_hybrid_rrf: 1/(k+rank_dense) + 1/(k+rank_fts)."""
    score = defaultdict(float)
    for r, cid in enumerate(dense_ids, 1):
        score[cid] += 1.0 / (k + r)
    for r, cid in enumerate(fts_ids, 1):
        score[cid] += 1.0 / (k + r)
    return [cid for cid, _ in sorted(score.items(), key=lambda kv: -kv[1])]


def bootstrap_ci(values, n_boot=2000, seed=31):
    import numpy as np
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), size=(n_boot, len(v)))
    means = v[idx].mean(axis=1)
    return float(v.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def cluster_bootstrap_ci(items, metric_key, cluster_key="cluster_id", n_boot=2000, seed=31, min_clusters=3):
    """
    Cluster Bootstrap (Resampling theo cụm cluster_id):
    Bảo toàn tính phụ thuộc nội cụm (intra-cluster correlation).
    Nếu số cụm < min_clusters (mặc định 3 cụm theo S8), trả về CI = (None, None).
    """
    import numpy as np
    if not items:
        return 0.0, None, None

    clusters = defaultdict(list)
    for it in items:
        cid = it.get(cluster_key) or it.get("id")
        clusters[cid].append(float(it.get(metric_key, 0.0)))

    c_keys = list(clusters.keys())
    all_vals = [v for vals in clusters.values() for v in vals]
    mean_val = float(np.mean(all_vals)) if all_vals else 0.0
    if len(c_keys) < min_clusters:
        return round(mean_val, 4), None, None

    rng = np.random.default_rng(seed)
    boot_means = []
    for _ in range(n_boot):
        sampled_cids = rng.choice(c_keys, size=len(c_keys), replace=True)
        sampled_vals = []
        for cid in sampled_cids:
            sampled_vals.extend(clusters[cid])
        boot_means.append(np.mean(sampled_vals))

    lo = float(np.percentile(boot_means, 2.5))
    hi = float(np.percentile(boot_means, 97.5))
    return round(mean_val, 4), round(lo, 4), round(hi, 4)


def cluster_paired_bootstrap(items_a, items_b, metric_key, cluster_key="cluster_id", n_boot=2000, seed=31):
    """Chênh lệch trung bình theo cụm (a - b), CI 95% và p-value hai phía."""
    import numpy as np
    clusters = defaultdict(list)
    for a, b in zip(items_a, items_b):
        cid = a.get(cluster_key) or a.get("id")
        diff = float(a.get(metric_key, 0.0)) - float(b.get(metric_key, 0.0))
        clusters[cid].append(diff)

    c_keys = list(clusters.keys())
    all_diffs = [v for vals in clusters.values() for v in vals]
    mean_diff = float(np.mean(all_diffs)) if all_diffs else 0.0
    if len(c_keys) <= 1:
        return round(mean_diff, 4), round(mean_diff, 4), round(mean_diff, 4), 1.0

    rng = np.random.default_rng(seed)
    boot_means = []
    for _ in range(n_boot):
        sampled_cids = rng.choice(c_keys, size=len(c_keys), replace=True)
        sampled_vals = []
        for cid in sampled_cids:
            sampled_vals.extend(clusters[cid])
        boot_means.append(np.mean(sampled_vals))

    means_arr = np.asarray(boot_means)
    lo = float(np.percentile(means_arr, 2.5))
    hi = float(np.percentile(means_arr, 97.5))
    p = 2.0 * min(float((means_arr <= 0).mean()), float((means_arr >= 0).mean()))
    return round(mean_diff, 4), round(lo, 4), round(hi, 4), round(min(p, 1.0), 5)


# ----------------------------------------------------------------------------
# Truy vấn SQL (chỉ SELECT)
# ----------------------------------------------------------------------------
SQL_DENSE = """
SELECT c.id::text, c.parent_id::text, c.content, c.metadata->>'title' AS title
FROM document_chunks c
ORDER BY c.embedding <=> %s::vector ASC
LIMIT %s
"""
SQL_FTS_AND = """
WITH q AS (SELECT websearch_to_tsquery('simple', public.unaccent(%s)) AS tq)
SELECT c.id::text, c.parent_id::text, c.content, c.metadata->>'title' AS title
FROM document_chunks c, q
WHERE c.fts_tokens @@ q.tq
ORDER BY ts_rank_cd(c.fts_tokens, q.tq) DESC
LIMIT %s
"""
SQL_FTS_OR = """
WITH q AS (SELECT replace(plainto_tsquery('simple', public.unaccent(%s))::text, ' & ', ' | ')::tsquery AS tq)
SELECT c.id::text, c.parent_id::text, c.content, c.metadata->>'title' AS title
FROM document_chunks c, q
WHERE c.fts_tokens @@ q.tq
ORDER BY ts_rank_cd(c.fts_tokens, q.tq) DESC
LIMIT %s
"""
SQL_HYBRID_PROD = """
SELECT id::text, parent_id::text, content, metadata->>'title' AS title
FROM public.match_chunks_hybrid_rrf(%s, %s::vector, %s)
"""


def vec_literal(vec):
    return "[" + ",".join(f"{float(x):.8f}" for x in vec) + "]"


def fetch(cur, sql, params):
    cur.execute(sql, params)
    return [dict(zip(("id", "parent_id", "content", "title"), r)) for r in cur.fetchall()]


def rerank(reranker, question, rows):
    if not rows:
        return rows
    pairs = [(question, (r.get("title") or "") + "\n" + (r.get("content") or "")) for r in rows]
    scores = reranker.predict(pairs, batch_size=32)
    out = []
    for r, s in zip(rows, scores):
        s = float(s)
        s = s if 0.0 <= s <= 1.0 else 1.0 / (1.0 + math.exp(-s))
        out.append((s, r))
    out.sort(key=lambda t: -t[0])
    return [r for _, r in out]


def print_sql_rpc_comparison():
    print("=" * 80)
    print("📋 ĐỐI SOÁT TRỰC TIẾP SQL TRUY XUẤT VỚI PRODUCTION RPC")
    print("Tài liệu tham chiếu: evaluation_context/02_rpc_functions.md (Mục 1.1)")
    print("=" * 80)
    print("\n1. ĐỊNH NGHĨA RPC PRODUCTION (match_chunks_hybrid_rrf):")
    print("""
CREATE OR REPLACE FUNCTION public.match_chunks_hybrid_rrf(query_text text, query_embedding vector, match_count integer DEFAULT 15, rrf_k integer DEFAULT 60)
 RETURNS TABLE(id uuid, document_id uuid, parent_id uuid, content text, parent_content text, injected_content text, metadata jsonb, source_url text, rrf_score double precision, chunk_index integer)
 LANGUAGE sql AS $function$
WITH vector_search AS (
    SELECT c.id, ROW_NUMBER() OVER (ORDER BY c.embedding <=> query_embedding ASC) AS vector_rank
    FROM document_chunks c ORDER BY c.embedding <=> query_embedding ASC
    LIMIT GREATEST(match_count * 2, 60)
),
keyword_search AS (
    SELECT c.id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.fts_tokens, websearch_to_tsquery('simple', public.unaccent(query_text))) DESC) AS keyword_rank
    FROM document_chunks c WHERE c.fts_tokens @@ websearch_to_tsquery('simple', public.unaccent(query_text))
    LIMIT GREATEST(match_count * 2, 60)
),
rrf_fusion AS (
    SELECT COALESCE(v.id, k.id) AS chunk_id,
        (COALESCE(1.0 / (rrf_k + v.vector_rank), 0.0) + COALESCE(1.0 / (rrf_k + k.keyword_rank), 0.0)) AS rrf_score
    FROM vector_search v FULL OUTER JOIN keyword_search k ON v.id = k.id
)
SELECT c.id, c.document_id, c.parent_id, c.content, COALESCE(p.content, c.content) AS parent_content, c.injected_content, c.metadata, d.source_url, f.rrf_score, c.chunk_index
FROM rrf_fusion f JOIN document_chunks c ON c.id = f.chunk_id
LEFT JOIN document_parents p ON c.parent_id = p.id
LEFT JOIN documents d ON c.document_id = d.id
ORDER BY f.rrf_score DESC LIMIT match_count;
$function$;
    """.strip())

    print("\n2. CÂU LỆNH SQL ĐƯỢC THI CÔNG TRONG eval_retrieval_parent_level.py:")
    print("--- [A] SQL_DENSE ---")
    print(SQL_DENSE.strip())
    print("\n--- [B] SQL_FTS_AND (Production FTS Branch) ---")
    print(SQL_FTS_AND.strip())
    print("\n--- [C] SQL_FTS_OR (Biến thể nghiên cứu, dựng bằng SQL thuần, không sửa DB) ---")
    print(SQL_FTS_OR.strip())
    print("\n--- [D] SQL_HYBRID_PROD (Gọi trực tiếp RPC Production) ---")
    print(SQL_HYBRID_PROD.strip())
    print("\nĐỐI SOÁT KHỚP:")
    print(" - Dense metric: c.embedding <=> query_embedding ASC (Cosine distance 768-dim) -> KHỚP 100%")
    print(" - Sparse parser: websearch_to_tsquery('simple', public.unaccent(query_text)) -> KHỚP 100%")
    print(" - Sparse ranking: ts_rank_cd(c.fts_tokens, q.tq) DESC -> KHỚP 100%")
    print(" - Candidate limit: GREATEST(match_count * 2, 60) -> KHỚP 100%")
    print(" - RRF fusion formula: 1.0/(60 + r_dense) + 1.0/(60 + r_sparse) -> KHỚP 100%")
    print("=" * 80 + "\n")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(ROOT, "evaluation", "data", "v1_candidates.jsonl"))
    ap.add_argument("--subset", default="", help="Lọc theo subset (ví dụ: POLICY_FACTOID)")
    ap.add_argument("--candidates", type=int, default=int(os.getenv("RAG_CANDIDATE_COUNT", "30")))
    ap.add_argument("--max-samples", type=int, default=0, help="0 = dùng toàn bộ")
    ap.add_argument("--only-reviewed", action="store_true", default=True, help="chỉ dùng mẫu đã được duyệt, loại bỏ not_vetted")
    ap.add_argument("--reference", default="hybrid_prod+rerank")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--output", default=os.path.join(RESULTS_DIR, "eval_retrieval_parent_results.json"), help="Đường dẫn file JSON đầu ra")
    ap.add_argument("--print-sql", action="store_true", help="In câu lệnh SQL và so sánh chi tiết với RPC Production")
    ap.add_argument("--test-synthetic", action="store_true", help="Chạy kiểm thử bằng dữ liệu tổng hợp (synthetic approved data)")
    args = ap.parse_args()

    if args.print_sql:
        print_sql_rpc_comparison()

    if args.test_synthetic:
        print("🧪 CHẾ ĐỘ TEST DỮ LIỆU TỔNG HỢP (SYNTHETIC BENCHMARK TEST)...")
        # Sinh 10 mẫu synthetic với đầy đủ thuộc tính để kiểm thử pipeline
        mock_samples = []
        for i in range(12):
            cid = f"c_{i // 2}"
            sub = "POLICY_FACTOID" if i < 8 else "ARITHMETIC_REASONING"
            style = "concise" if i % 2 == 0 else "conversational"
            topic = "regulation" if i % 3 == 0 else ("procedure" if i % 3 == 1 else "service_info")
            is_derived = (i >= 10)
            mock_samples.append({
                "id": f"SYNTH_{i:04d}",
                "cluster_id": cid,
                "question": f"Câu hỏi kiểm thử tổng hợp số {i} về quy chế học vụ?",
                "ground_truth_parent_ids": [f"PARENT_P{i % 4}"],
                "subset": sub,
                "style": style,
                "topic_type": topic,
                "derived_from_id": f"SYNTH_{i-10:04d}" if is_derived else None,
                "review_status": "approved"
            })
        samples = mock_samples
    else:
        if not os.path.exists(args.dataset):
            print(f"❌ Không tìm thấy tập dữ liệu: {args.dataset}")
            return
        samples = [json.loads(l) for l in open(args.dataset, encoding="utf-8") if l.strip()]
        samples = [s for s in samples if s.get("ground_truth_parent_ids")]
        if args.subset:
            samples = [s for s in samples if s.get("subset") == args.subset]
        if args.only_reviewed:
            approved_statuses = "approved_both,llm_approved_only,human_approved,human_approved_part1,human_approved_part2".split(",")
            samples = [
                s for s in samples
                if s.get("status") != "not_vetted" and (
                    s.get("review_status") == "approved"
                    or s.get("status") in approved_statuses
                )
            ]
        if args.max_samples:
            samples = samples[:args.max_samples]

    if not samples:
        print("⚠️ [AN TOÀN] Không tìm thấy mẫu review_status=approved nào trong tập dữ liệu thật!")
        print("   Theo quy định: KHÔNG CHẠY TRÊN DỮ LIỆU THẬT KHI CHƯA ĐƯỢC DUYỆT.")
        print("   Vui lòng dùng cờ --test-synthetic để kiểm thử bằng dữ liệu tổng hợp.")
        return

    def is_short_or_derived(s):
        return s.get("style") == "short_keywords"

    # Đảm bảo mọi mẫu đều có cluster_ci_id (nếu chưa có thì gán bằng assign_cluster_ci_ids)
    if any(not s.get("cluster_ci_id") for s in samples):
        from evaluation.data_gen.split_dataset import assign_cluster_ci_ids
        assign_cluster_ci_ids(samples)

    # Tách mẫu n chính (loại bỏ short_keywords)
    main_samples = [s for s in samples if not is_short_or_derived(s)]
    derived_samples = [s for s in samples if is_short_or_derived(s)]
    main_clusters = len({s.get("cluster_ci_id") or s.get("cluster_id") or s["id"] for s in main_samples})
    derived_clusters = len({s.get("cluster_ci_id") or s.get("cluster_id") or s["id"] for s in derived_samples})
    total_clusters = len({s.get("cluster_ci_id") or s.get("cluster_id") or s["id"] for s in samples})
    print(f"Tổng số mẫu nạp: {len(samples)} ({total_clusters} cụm cluster_ci_id) | Mẫu chính (không gồm short_keywords): {len(main_samples)} ({main_clusters} cụm) | Mẫu short_keywords: {len(derived_samples)} ({derived_clusters} cụm)")

    config_names = "dense,fts_and,fts_or,hybrid_prod,hybrid_or,dense+rerank,fts_and+rerank,fts_or+rerank,hybrid_prod+rerank,hybrid_or+rerank".split(",")
    per_cfg = {c: [] for c in config_names}
    fts_and_empty = 0
    N = args.candidates

    if args.test_synthetic:
        # Mock retrieval kết quả để test logic tính điểm và bootstrap theo cụm
        for i, s in enumerate(samples, 1):
            gold = s["ground_truth_parent_ids"]
            # Giả lập danh sách ứng viên
            for c in config_names:
                # Giả lập hit ngẫu nhiên có kiểm soát
                mock_parents = [f"PARENT_P{k}" for k in range(5)]
                if "hybrid" in c:
                    mock_parents.insert(0, gold[0])
                m = per_query_metrics(mock_parents, gold)
                m["id"] = s["id"]
                m["cluster_id"] = s.get("cluster_ci_id") or s.get("cluster_id") or s["id"]
                m["cluster_ci_id"] = m["cluster_id"]
                m["subset"] = s.get("subset")
                m["style"] = s.get("style", "concise")
                m["topic_type"] = s.get("topic_type", "general")
                m["derived_from_id"] = s.get("derived_from_id")
                per_cfg[c].append(m)
    else:
        import re
        import unicodedata
        import psycopg2
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
        load_dotenv(os.path.join(ROOT, "services", "academic_chatbot_service", ".env"))
        from app.services.rag_service import get_query_embedding, get_reranker, get_supabase_client

        db_url = os.environ.get("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")
        cur = None
        supabase = None
        try:
            conn = psycopg2.connect(db_url, connect_timeout=3)
            conn.set_session(readonly=True, autocommit=True)
            cur = conn.cursor()
        except Exception:
            supabase = get_supabase_client()

        def _strip_accents(text: str) -> str:
            t = unicodedata.normalize("NFD", text)
            t = "".join(c for c in t if unicodedata.category(c) != "Mn")
            return unicodedata.normalize("NFC", t).replace("đ", "d").replace("Đ", "D")

        def _clean_fts_tokens(text: str) -> list:
            cl = re.sub(r"[^\w\s]", " ", _strip_accents(text)).strip()
            return [w for w in cl.split() if len(w) > 1]

        def _norm_sb_rows(rows):
            out_r = []
            for r in (rows or []):
                meta = r.get("metadata") or {}
                out_r.append({
                    "id": str(r.get("id", "")),
                    "parent_id": str(r.get("parent_id", "")) if r.get("parent_id") else None,
                    "content": r.get("content") or "",
                    "title": r.get("title") or meta.get("title") or ""
                })
            return out_r

        import time
        def _exec_sb(fn, retries=5):
            for att in range(retries):
                try:
                    return fn().execute().data
                except Exception as e:
                    if att + 1 == retries:
                        raise e
                    time.sleep(2.0 * (att + 1))

        reranker = get_reranker()
        dense_lim = max(N * 2, 60)

        for i, s in enumerate(samples, 1):
            q = s["question"]
            gold = set(s["ground_truth_parent_ids"])
            raw_emb = await get_query_embedding(q)
            emb = vec_literal(raw_emb)

            if cur is not None:
                dense_rows = fetch(cur, SQL_DENSE, (emb, dense_lim))
                and_rows = fetch(cur, SQL_FTS_AND, (q, dense_lim))
                or_rows = fetch(cur, SQL_FTS_OR, (q, dense_lim))
                hyb_prod = fetch(cur, SQL_HYBRID_PROD, (q, emb, N))
            else:
                dense_rows = _norm_sb_rows(
                    _exec_sb(lambda: supabase.rpc("match_chunks_hybrid_rrf", {"query_text": "", "query_embedding": raw_emb, "match_count": dense_lim}))
                )
                toks = _clean_fts_tokens(q)
                fts_and_q = " ".join(toks) if toks else _strip_accents(q)
                fts_or_q = " or ".join(toks) if toks else _strip_accents(q)
                and_rows = _norm_sb_rows(
                    _exec_sb(lambda: supabase.table("document_chunks").select("id,parent_id,content,metadata").wfts("fts_tokens", fts_and_q).limit(dense_lim))
                )
                or_rows = _norm_sb_rows(
                    _exec_sb(lambda: supabase.table("document_chunks").select("id,parent_id,content,metadata").wfts("fts_tokens", fts_or_q).limit(dense_lim))
                )
                hyb_prod = _norm_sb_rows(
                    _exec_sb(lambda: supabase.rpc("match_chunks_hybrid_rrf", {"query_text": q, "query_embedding": raw_emb, "match_count": N}))
                )
            if not and_rows:
                fts_and_empty += 1

            by_id = {r["id"]: r for r in dense_rows + or_rows}
            hyb_or_ids = rrf_fuse([r["id"] for r in dense_rows], [r["id"] for r in or_rows])[:N]
            hyb_or = [by_id[x] for x in hyb_or_ids]

            lists = {
                "dense": dense_rows[:N],
                "fts_and": and_rows[:N],
                "fts_or": or_rows[:N],
                "hybrid_prod": hyb_prod,
                "hybrid_or": hyb_or,
            }
            lists["dense+rerank"] = rerank(reranker, q, lists["dense"])
            lists["fts_and+rerank"] = rerank(reranker, q, lists["fts_and"])
            lists["fts_or+rerank"] = rerank(reranker, q, lists["fts_or"])
            lists["hybrid_prod+rerank"] = rerank(reranker, q, lists["hybrid_prod"])
            lists["hybrid_or+rerank"] = rerank(reranker, q, lists["hybrid_or"])

            for c in config_names:
                ranked = dedupe_to_parents([(r["id"], r["parent_id"]) for r in lists[c]])
                m = per_query_metrics(ranked, gold)
                m["id"] = s["id"]
                m["cluster_id"] = s.get("cluster_ci_id") or s.get("cluster_id") or s["id"]
                m["cluster_ci_id"] = m["cluster_id"]
                m["subset"] = s.get("subset")
                m["style"] = s.get("style", "concise")
                m["topic_type"] = s.get("topic_type", "general")
                m["derived_from_id"] = s.get("derived_from_id")
                m["ranked_parents_top10"] = ranked[:10]
                m["question"] = q
                m["gold_parents"] = sorted(list(gold))
                m["fts_and_empty"] = (not and_rows)
                per_cfg[c].append(m)
            if i % 20 == 0:
                print(f"  {i}/{len(samples)}")

    # 1. Tổng hợp metrics sử dụng CLUSTER BOOTSTRAP (mỗi nhóm <3 cụm thì CI=None)
    metric_keys = [f"{m}@{k}" for m in "hit,mrr,recall,all_hit,ndcg".split(",") for k in (1, 3, 5, 10, 30)]
    all_summary = {}
    summary = {}
    for c in config_names:
        all_summary[c] = {}
        summary[c] = {}
        all_cfg_items = per_cfg[c]
        main_cfg_items = [r for r in per_cfg[c] if not is_short_or_derived(r)]
        for mk in metric_keys:
            mean_a, lo_a, hi_a = cluster_bootstrap_ci(all_cfg_items, mk, cluster_key="cluster_id", n_boot=args.n_boot, seed=31)
            all_summary[c][mk] = {"mean": mean_a, "ci95_cluster": [lo_a, hi_a] if lo_a is not None else None}
            mean, lo, hi = cluster_bootstrap_ci(main_cfg_items, mk, cluster_key="cluster_id", n_boot=args.n_boot, seed=31)
            summary[c][mk] = {"mean": mean, "ci95_cluster": [lo, hi] if lo is not None else None}

    # 2. Paired Cluster Bootstrap so với cấu hình tham chiếu (hybrid_prod+rerank)
    ref = args.reference
    paired = {}
    main_ref_items = [r for r in per_cfg[ref] if not is_short_or_derived(r)]
    for c in config_names:
        if c == ref:
            continue
        paired[c] = {}
        main_c_items = [r for r in per_cfg[c] if not is_short_or_derived(r)]
        for mk in "hit@1,hit@3,hit@5,mrr@5,mrr@10,recall@30".split(","):
            d, lo, hi, p = cluster_paired_bootstrap(main_c_items, main_ref_items, mk, cluster_key="cluster_id", n_boot=args.n_boot, seed=31)
            paired[c][mk] = {"diff_vs_ref": d, "ci95_cluster": [lo, hi], "p": p}

    # 3. Phân rã riêng cho short_keywords (derived_from_id hoặc style == short_keywords)
    short_kw_summary = {}
    if derived_samples:
        for c in config_names:
            short_kw_items = [r for r in per_cfg[c] if is_short_or_derived(r)]
            short_kw_summary[c] = {}
            for mk in metric_keys:
                mean, lo, hi = cluster_bootstrap_ci(short_kw_items, mk, cluster_key="cluster_id", n_boot=args.n_boot, seed=31)
                short_kw_summary[c][mk] = {"mean": mean, "ci95_cluster": [lo, hi] if lo is not None else None}

    # 4. Phân tích <= 10 ca trượt top-5 (trên cấu hình tham chiếu ref và/hoặc hybrid_prod)
    from evaluation.judge.tasks import mask_pii_for_display
    parents_cache_path = os.path.join(ROOT, "evaluation", "data", "parent_content_cache.json")
    parents_cache = json.load(open(parents_cache_path, encoding="utf-8")) if os.path.exists(parents_cache_path) else {}

    def get_p_title(pid):
        pinfo = parents_cache.get(str(pid), {})
        t = pinfo.get("header_path") or (pinfo.get("content", "").splitlines()[0] if pinfo.get("content") else "") or str(pid)
        return f"{str(pid)[:8]} ({mask_pii_for_display(str(t).strip()[:80])})"

    top5_misses = []
    for idx_q in range(len(samples)):
        ref_item = per_cfg[ref][idx_q]
        # Thu thập mẫu trượt top-5 ở ref hoặc ở bất kỳ cấu hình chính nào (ưu tiên trượt ở ref trước)
        missed_cfgs = [c for c in config_names if per_cfg[c][idx_q].get("hit@5", 1.0) == 0.0]
        if ref_item.get("hit@5", 1.0) == 0.0 or missed_cfgs:
            top5_misses.append({
                "missed_in_ref": (ref_item.get("hit@5", 1.0) == 0.0),
                "id": ref_item["id"],
                "style": ref_item.get("style"),
                "cluster_id": ref_item.get("cluster_id"),
                "question_masked": mask_pii_for_display(ref_item.get("question", "")),
                "gold_parents": [get_p_title(p) for p in ref_item.get("gold_parents", [])],
                "ref_top5_parents": [get_p_title(p) for p in ref_item.get("ranked_parents_top10", [])[:5]],
                "ref_hit_at_1": ref_item.get("hit@1"),
                "ref_hit_at_3": ref_item.get("hit@3"),
                "ref_hit_at_5": ref_item.get("hit@5"),
                "ref_hit_at_10": ref_item.get("hit@10"),
                "fts_and_empty": ref_item.get("fts_and_empty"),
                "missed_configs": missed_cfgs
            })
    top5_misses.sort(key=lambda x: (not x["missed_in_ref"], -len(x["missed_configs"]), x["id"]))
    top5_misses_10 = top5_misses[:10]

    out = {
        "n_total": len(samples),
        "n_clusters_total": total_clusters,
        "n_main": len(main_samples),
        "n_clusters_main": main_clusters,
        "n_derived": len(derived_samples),
        "n_clusters_derived": derived_clusters,
        "candidates": N,
        "reference": ref,
        "fts_and_empty_count": fts_and_empty,
        "fts_and_empty_rate": fts_and_empty / max(len(samples), 1),
        "all_combined_summary": all_summary,
        "cluster_bootstrap_summary": summary,
        "paired_vs_reference": paired,
        "short_keywords_summary": short_kw_summary,
        "top5_misses_analysis": top5_misses_10
    }

    os.makedirs(os.path.dirname(args.output) or RESULTS_DIR, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    def fmt(c, mk, tbl=summary):
        m = tbl[c][mk]
        ci = m["ci95_cluster"]
        if ci is None or ci[0] is None:
            return f"{m['mean']:.3f} (CI=None)"
        return f"{m['mean']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"

    lines = [
        f"## 1. Bảng Truy Xuất Mức Parent — Toàn Bộ Subset (n={len(samples)} mẫu, {total_clusters} cụm, Ứng viên N={N})",
        f"Tỷ lệ truy vấn có nhánh FTS_AND rỗng (toàn bộ {len(samples)} mẫu, {total_clusters} cụm): **{fts_and_empty}/{len(samples)} ({out['fts_and_empty_rate']:.1%})**\n",
        "| Cấu hình | Hit@1 (Any) | Hit@3 (Any) | Hit@5 (Any) | MRR@5 | MRR@10 | Recall@5 (Mọi Gold) | Recall@10 (Mọi Gold) | All-Hit@5 (Đủ Gold) | Recall@30 |",
        "|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|"
    ]
    for c in config_names:
        lines.append(f"| {c} | {fmt(c,'hit@1',all_summary)} | {fmt(c,'hit@3',all_summary)} | {fmt(c,'hit@5',all_summary)} | {fmt(c,'mrr@5',all_summary)} | {fmt(c,'mrr@10',all_summary)} | {fmt(c,'recall@5',all_summary)} | {fmt(c,'recall@10',all_summary)} | {fmt(c,'all_hit@5',all_summary)} | {fmt(c,'recall@30',all_summary)} |")

    lines.extend([
        f"\n## 2. Bảng Truy Xuất Mức Parent — Nhóm Normal / Chính (n={len(main_samples)} mẫu, {main_clusters} cụm)",
        "| Cấu hình | Hit@1 (Normal) | Hit@3 (Normal) | Hit@5 (Normal) | MRR@5 (Normal) | MRR@10 (Normal) | Recall@5 (Normal) | Recall@10 (Normal) | All-Hit@5 (Normal) | Recall@30 (Normal) |",
        "|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|"
    ])
    for c in config_names:
        lines.append(f"| {c} | {fmt(c,'hit@1')} | {fmt(c,'hit@3')} | {fmt(c,'hit@5')} | {fmt(c,'mrr@5')} | {fmt(c,'mrr@10')} | {fmt(c,'recall@5')} | {fmt(c,'recall@10')} | {fmt(c,'all_hit@5')} | {fmt(c,'recall@30')} |")

    if derived_samples:
        lines.extend([
            f"\n## 3. Bảng Truy Xuất Mức Parent — Nhóm short_keywords (n={len(derived_samples)} mẫu, {derived_clusters} cụm)",
            "| Cấu hình | Hit@1 (short_kw) | Hit@3 (short_kw) | Hit@5 (short_kw) | MRR@5 (short_kw) | MRR@10 (short_kw) | Recall@5 (short_kw) | Recall@30 (short_kw) |",
            "|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|"
        ])
        for c in config_names:
            lines.append(f"| {c} | {fmt(c,'hit@1',short_kw_summary)} | {fmt(c,'hit@3',short_kw_summary)} | {fmt(c,'hit@5',short_kw_summary)} | {fmt(c,'mrr@5',short_kw_summary)} | {fmt(c,'mrr@10',short_kw_summary)} | {fmt(c,'recall@5',short_kw_summary)} | {fmt(c,'recall@30',short_kw_summary)} |")

    lines.append("\n## 4. Phân Tích <= 10 Ca Trượt Top-5 (Top-5 Misses)")
    ref_miss_cnt = sum(1 for x in top5_misses if x["missed_in_ref"])
    lines.append(f"- Số ca trượt Top-5 trên cấu hình tham chiếu `{ref}`: **{ref_miss_cnt}/{len(samples)}**")
    lines.append(f"- Số ca trượt Top-5 trên ít nhất 1 cấu hình bất kỳ (bao gồm `fts_and`, `dense`, ...): **{len(top5_misses)}/{len(samples)}** (hiển thị tối đa 10 ca):")
    for idx_m, ms in enumerate(top5_misses_10, 1):
        lines.append(
            f"  {idx_m}. **{ms['id']}** (`style={ms['style']}`, `cluster={ms['cluster_id']}`, `missed_in_{ref}={ms['missed_in_ref']}`, `fts_and_empty={ms['fts_and_empty']}`):\n"
            f"     - Câu hỏi: `{ms['question_masked']}`\n"
            f"     - Gold parent: `{'; '.join(ms['gold_parents'])}`\n"
            f"     - Top-5 `{ref}`: `{'; '.join(ms['ref_top5_parents'])}`\n"
            f"     - Cấu hình bị trượt Top-5: `{ms['missed_configs']}`"
        )

    lines.append("\n*Ghi chú: Giá trị là trung bình [CI 95% Cluster Bootstrap theo cluster_id; nếu nhóm có <3 cụm thì CI=None].*")

    print("\n".join(lines))
    print(f"\n✅ Đã lưu kết quả truy xuất vào {args.output}")


if __name__ == "__main__":
    asyncio.run(main())
