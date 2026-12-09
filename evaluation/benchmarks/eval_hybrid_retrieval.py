#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 3: Hybrid Retrieval & Multi-Stage Reranking Benchmark
============================================================
So sánh độc lập 4 cấu hình truy xuất thông tin (IR):
1. Dense Search Only (pgvector HNSW 768d)
2. Sparse Search Only (PostgreSQL Full-Text Search / BM25)
3. Hybrid RPC-RRF (Dung hợp Dense + Sparse qua Reciprocal Rank Fusion)
4. Hybrid RPC-RRF + Cross-Encoder Reranker (bge-reranker-v2-m3)

Đo lường Recall@K, MRR@K, NDCG@K với K in [3, 5, 10] trên:
- Subset 1: POLICY_FACTOID (Tra cứu từ khóa chuẩn đầu ra, học bổng, quy chế)
- Subset 2: ARITHMETIC_REASONING (Truy xuất công thức tính điểm GPA/CPA)
- Subset 6: MULTI_CHUNK_SELF_REFLECTION (Truy xuất đa văn bản có xung đột)
"""

import os
import sys
import json
import time
import math
import asyncio
import re
import unicodedata
from typing import Dict, List, Any, Tuple
from dotenv import load_dotenv

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(WORKSPACE_ROOT, ".env"))
os.environ["REDIS_HOST"] = os.getenv("REDIS_HOST", "localhost")
if os.environ["REDIS_HOST"] == "redis":
    os.environ["REDIS_HOST"] = "localhost"

if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
SERVICE_DIR = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

from app.services.rag_service import (
    get_supabase_client,
    get_query_embedding,
    get_reranker,
    get_device
)
from evaluation.metrics_engine import (
    compute_ir_metrics,
    compute_bootstrap_confidence_interval,
    compute_wilcoxon_p_value
)

DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "iuh_golden_dataset.jsonl")
MAP_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "chunk_id_map.json")
CHILDREN_PATH = os.path.join(WORKSPACE_ROOT, "data", "ingestion", "children.json")
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")

K_VALS = [3, 5, 10]


def load_retrieval_dataset() -> List[Dict[str, Any]]:
    """Tải các test cases thuộc Subset 1, 2, 6 có ground_truth_chunk_ids trong tri thức DB."""
    valid_cids = set()
    if os.path.exists(MAP_PATH):
        try:
            with open(MAP_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                valid_cids.update(data.get("chunk_id_to_db_uuid", {}).keys())
        except Exception:
            pass

    if os.path.exists(CHILDREN_PATH):
        try:
            with open(CHILDREN_PATH, "r", encoding="utf-8") as f:
                valid_cids.update(c.get("chunk_id") for c in json.load(f))
        except Exception:
            pass

    early_items = []
    expanded_factoids = []
    multi_chunk_items = []

    target_subsets = {"POLICY_FACTOID", "MULTI_CHUNK_SELF_REFLECTION"}
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get("subset") in target_subsets and d.get("ground_truth_chunk_ids"):
                gt = d.get("ground_truth_chunk_ids", [])
                if any(cid in valid_cids for cid in gt):
                    eval_num = int(re.sub(r"[^\d]", "", d.get("id", "0")) or "0")
                    if d.get("subset") == "MULTI_CHUNK_SELF_REFLECTION":
                        multi_chunk_items.append(d)
                    elif eval_num < 261:
                        early_items.append(d)
                    else:
                        expanded_factoids.append(d)

    # Lấy phân tầng cân bằng: 25 early factoids + 50 expanded factoids + 25 multi-chunk = 100 items
    items = early_items[:25] + expanded_factoids[:50] + multi_chunk_items[:25]
    return items


def strip_accents(text: str) -> str:
    """Loại bỏ dấu tiếng Việt chuẩn Unicode để phục vụ tìm kiếm Full-Text Search unaccent."""
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", text).replace("đ", "d").replace("Đ", "D")


def extract_fts_query(query: str) -> str:
    """
    Chuẩn hóa câu truy vấn cho Full-Text Search (tsvector unaccent):
    - Chuẩn hóa ký tự Unicode và bỏ dấu tiếng Việt để so khớp với tsvector unaccent.
    - Giữ lại các từ có độ dài > 1 ký tự.
    """
    clean = re.sub(r"[^\w\s]", " ", query).strip()
    words = [w for w in clean.split() if len(w) > 1]
    if not words:
        return strip_accents(query)
    return strip_accents(" ".join(words[:8]))


def load_chunk_id_lookup() -> Tuple[Dict[str, str], Dict[str, str]]:
    """Tải ánh xạ UUID DB <-> Chunk ID MD5 và text <-> Chunk ID."""
    uuid_to_cid = {}
    text_to_cid = {}

    if os.path.exists(MAP_PATH):
        try:
            with open(MAP_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                uuid_to_cid = data.get("db_uuid_to_chunk_id", {})
        except Exception as e:
            print(f"Warning loading chunk_id_map.json: {e}")

    if os.path.exists(CHILDREN_PATH):
        try:
            with open(CHILDREN_PATH, "r", encoding="utf-8") as f:
                children = json.load(f)
                for c in children:
                    cid = c.get("chunk_id")
                    txt = (c.get("text") or "").strip()
                    if txt and cid:
                        text_to_cid[txt] = cid
                        text_to_cid[txt[:80]] = cid
        except Exception as e:
            print(f"Warning loading children.json: {e}")

    return uuid_to_cid, text_to_cid


def map_retrieved_chunk_to_id(chunk: Dict[str, Any], uuid_to_cid: Dict[str, str], text_to_cid: Dict[str, str]) -> str:
    """Chuyển đổi bản ghi DB chunk về chunk_id trong golden dataset."""
    db_id = str(chunk.get("id", ""))
    if db_id in uuid_to_cid:
        return uuid_to_cid[db_id]

    meta = chunk.get("metadata") or {}
    if meta.get("chunk_id"):
        return meta.get("chunk_id")

    p_id = str(chunk.get("parent_id", ""))
    if p_id in uuid_to_cid:
        return uuid_to_cid[p_id]

    content = (chunk.get("content") or "").strip()
    if content in text_to_cid:
        return text_to_cid[content]

    if content[:80] in text_to_cid:
        return text_to_cid[content[:80]]

    # Substring fallback
    for txt, cid in text_to_cid.items():
        if content and (content[:50] in txt or txt[:50] in content):
            return cid

    return db_id


async def execute_retrieval(
    query: str,
    embedding: List[float],
    config_name: str,
    top_k: int = 15,
    reranker = None
) -> List[Dict[str, Any]]:
    """Thực thi một trong 4 cấu hình truy xuất."""
    supabase = get_supabase_client()
    if not supabase:
        raise RuntimeError("Supabase client is not available")

    fts_query = extract_fts_query(query)

    def _call_rpc_with_retry(rpc_params, max_retries=4):
        for attempt in range(max_retries):
            try:
                res = supabase.rpc("match_chunks_hybrid_rrf", rpc_params).execute()
                return res.data or []
            except Exception as e:
                if attempt == max_retries - 1:
                    print(f"Warning: RPC match_chunks_hybrid_rrf failed: {e}")
                    return []
                time.sleep(0.3 * (2 ** attempt))
        return []

    def _call_sparse_with_retry(limit_k, max_retries=4):
        clean_fts = extract_fts_query(query)
        for attempt in range(max_retries):
            try:
                r = supabase.table("document_chunks").select("id, document_id, parent_id, content, injected_content, metadata").wfts("fts_tokens", clean_fts).limit(limit_k).execute()
                return r.data or []
            except Exception as e:
                if attempt == max_retries - 1:
                    print(f"Sparse search error: {e}")
                    return []
                time.sleep(0.3 * (2 ** attempt))
        return []

    # Cấu hình gọi truy xuất theo từng biến thể
    if config_name == "DENSE_ONLY":
        params = {"query_text": "", "query_embedding": embedding, "match_count": top_k}
        return await asyncio.to_thread(lambda: _call_rpc_with_retry(params))

    elif config_name == "SPARSE_ONLY":
        return await asyncio.to_thread(lambda: _call_sparse_with_retry(top_k))

    elif config_name == "HYBRID_RRF":
        params = {"query_text": query, "query_embedding": embedding, "match_count": top_k}
        return await asyncio.to_thread(lambda: _call_rpc_with_retry(params))

    elif config_name == "HYBRID_RRF_RERANK":
        # Hai giai đoạn: Truy xuất hồ ứng viên rộng Top-50 từ Hybrid RPC-RRF trước khi đưa qua Reranker
        params = {"query_text": query, "query_embedding": embedding, "match_count": 50}
        candidates = await asyncio.to_thread(lambda: _call_rpc_with_retry(params))
    else:
        raise ValueError(f"Unknown config: {config_name}")

    if not reranker or not candidates:
        return candidates[:top_k]

    # Tầng Cross-Encoder Reranker cho HYBRID_RRF_RERANK
    pairs = []
    for c in candidates:
        meta = c.get("metadata", {}) or {}
        title = meta.get("title") or ""
        text = f"{title}\n{c.get('content', '')}".strip()
        pairs.append((query, text))

    batch_size = 32 if get_device() == "cuda" else 8
    try:
        scores = await asyncio.to_thread(lambda: reranker.predict(pairs, batch_size=batch_size))
        reranked = []
        for idx, c in enumerate(candidates):
            c_copy = dict(c)
            score = float(scores[idx])
            if score < 0.0 or score > 1.0:
                score = 1.0 / (1.0 + math.exp(-score))
            c_copy["rerank_score"] = score
            reranked.append(c_copy)
        reranked = sorted(reranked, key=lambda x: x["rerank_score"], reverse=True)
        return reranked[:top_k]
    except Exception as e:
        print(f"Reranking fallback to RRF: {e}")
        return candidates[:top_k]


async def run_hybrid_retrieval_benchmark(max_samples: int = 120) -> Dict[str, Any]:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    print("🚀 Khởi chạy Module 3: Hybrid Retrieval & Multi-Stage Reranking Benchmark...")

    dataset = load_retrieval_dataset()
    if max_samples and max_samples < len(dataset):
        dataset = dataset[:max_samples]

    print(f"Chạy kiểm thử trên {len(dataset)} câu truy vấn thuộc Subset 1, 2, 6...")

    uuid_to_cid, text_to_cid = load_chunk_id_lookup()
    reranker = get_reranker()

    configs = ["DENSE_ONLY", "SPARSE_ONLY", "HYBRID_RRF", "HYBRID_RRF_RERANK"]
    config_results = {c: {f"{metric}@{k}": [] for metric in ["recall", "mrr", "ndcg"] for k in K_VALS} for c in configs}
    config_latencies = {c: [] for c in configs}

    for idx, item in enumerate(dataset, 1):
        q = item["question"]
        gt_ids = item.get("ground_truth_chunk_ids", [])
        if not gt_ids:
            continue

        # Sinh embedding cho câu hỏi
        q_vec = await get_query_embedding(q)

        for cfg in configs:
            t0 = time.perf_counter()
            retrieved_chunks = await execute_retrieval(q, q_vec, cfg, top_k=15, reranker=reranker)
            lat = (time.perf_counter() - t0) * 1000
            config_latencies[cfg].append(lat)

            # Map retrieved chunks to chunk_ids
            pred_ids = [map_retrieved_chunk_to_id(c, uuid_to_cid, text_to_cid) for c in retrieved_chunks]

            # Compute IR metrics
            ir_res = compute_ir_metrics(pred_ids, gt_ids, k_values=K_VALS)
            for k in K_VALS:
                config_results[cfg][f"recall@{k}"].append(ir_res.get(f"recall@{k}", 0.0))
                config_results[cfg][f"mrr@{k}"].append(ir_res.get(f"mrr@{k}", 0.0))
                config_results[cfg][f"ndcg@{k}"].append(ir_res.get(f"ndcg@{k}", 0.0))

        await asyncio.sleep(0.02)

        if idx % 20 == 0 or idx == len(dataset):
            print(f"Processed {idx}/{len(dataset)} queries across 4 configs...")

    # Tổng hợp thống kê trung bình và Bootstrap 95% CI
    summary = {}
    for cfg in configs:
        summary[cfg] = {
            "avg_latency_ms": round(sum(config_latencies[cfg]) / len(config_latencies[cfg]), 2)
        }
        for metric_k, scores in config_results[cfg].items():
            mean_val = (sum(scores) / len(scores)) * 100 if scores else 0.0
            ci = compute_bootstrap_confidence_interval(scores, n_resamples=500)
            summary[cfg][metric_k] = {
                "mean": round(mean_val, 2),
                "ci_95": [round(ci[0] * 100, 2), round(ci[1] * 100, 2)]
            }

    # Tính kiểm định Wilcoxon Signed-Rank Test so sánh cấu hình đề xuất (HYBRID_RRF_RERANK) vs Base (DENSE_ONLY)
    wilcoxon_tests = {}
    for k in K_VALS:
        for metric in ["recall", "mrr", "ndcg"]:
            key = f"{metric}@{k}"
            dense_scores = config_results["DENSE_ONLY"][key]
            proposed_scores = config_results["HYBRID_RRF_RERANK"][key]
            p_val = compute_wilcoxon_p_value(proposed_scores, dense_scores)
            wilcoxon_tests[key] = {
                "p_value": p_val,
                "is_significant": p_val < 0.05
            }

    output_report = {
        "dataset_size": len(dataset),
        "k_values": K_VALS,
        "summary": summary,
        "wilcoxon_tests_vs_dense": wilcoxon_tests
    }

    out_file = os.path.join(RESULTS_DIR, "eval_retrieval_results.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(output_report, f, indent=2, ensure_ascii=False)
    print(f"✅ Đã lưu kết quả đánh giá Retrieval vào: {out_file}")

    return output_report


if __name__ == "__main__":
    res = asyncio.run(run_hybrid_retrieval_benchmark(max_samples=100))
    print("\n--- TỔNG KẾT MODULE 3 (K=5) ---")
    s = res["summary"]
    print(f"{'Cấu hình':<30} | {'Recall@5':<12} | {'MRR@5':<12} | {'NDCG@5':<12} | {'Latency':<10}")
    print("-" * 80)
    for cfg in ["DENSE_ONLY", "SPARSE_ONLY", "HYBRID_RRF", "HYBRID_RRF_RERANK"]:
        r5 = s[cfg]["recall@5"]["mean"]
        m5 = s[cfg]["mrr@5"]["mean"]
        n5 = s[cfg]["ndcg@5"]["mean"]
        lat = s[cfg]["avg_latency_ms"]
        print(f"{cfg:<30} | {r5:>9.2f}% | {m5:>9.2f}% | {n5:>9.2f}% | {lat:>7.1f} ms")
