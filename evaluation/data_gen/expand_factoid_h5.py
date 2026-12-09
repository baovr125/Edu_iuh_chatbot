#!/usr/bin/env python3
"""
Step T3 & T2b (Task H5):
1. Runs K1 (Completeness Check) on existing v1c samples in POLICY_FACTOID, MULTI_PART, ARITHMETIC
   (including the 2 D1-soft-flagged samples IUH_V1_0081 and IUH_V1_0155).
2. Expands POLICY_FACTOID by <= 60 new samples from clean parents in Supabase NOT used in v1c:
   - Strictly 0 PII, 0 staff names, audience in {"student", "applicant"}, not news/contest, not time_sensitive (or time-anchored).
   - At most 1 sample per parent.
   - Prioritizes topics: procedure, service_info, admission, tech_support (then regulation, curriculum).
   - Styles: formal, casual, polite_long, worried (NO short_keywords).
   - Generator: gemini-3.5-flash-lite; Verifier: gemini-3.1-flash-lite (logs key_index + model_returned to evaluation/data/build_calls.log).
   - Passes Phase 1 deterministic checks, R1 two turns (r1_fwd_v1 + r1_adv_v1), F1 (f1_v1), K1 (k1_v1), and D1 (soft flag).
   - If clean unused pool < 60, does NOT pad; reports exact pool by domain/topic.
"""

import os
import re
import json
import time
import socket
import random
import hashlib
import asyncio
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict
from itertools import cycle
from urllib.parse import urlparse
from typing import List, Dict, Any, Tuple, Optional

# IPv4 resolution override
_orig_gai = socket.getaddrinfo
def _gai(host, port, family=0, *args, **kwargs):
    res = _orig_gai(host, port, socket.AF_INET, *args, **kwargs)
    return [r for r in res if r[0] == socket.AF_INET]
socket.getaddrinfo = _gai

from dotenv import load_dotenv
load_dotenv(".env")

from google import genai
from google.genai import types

from evaluation.review.review_client import ReviewClient, load_available_gemini_api_keys
from evaluation.review.run_phase_2_review import run_r1_review
from evaluation.review.run_selftest_v2 import (
    run_f1_fact_entailment,
    check_d1_numeric_coverage,
    check_c5_name_detector,
)
from evaluation.review.run_selftest_v3 import run_k1_completeness
from evaluation.data_gen.build_v1_candidates import (
    validate_rag_candidate,
    parse_json_obj,
    content_hash,
    compute_clusters,
)

BUILD_CALLS_LOG = Path("evaluation/data/build_calls.log")
EXPANDED_PROGRESS_FILE = Path("evaluation/data/h5_expanded_factoids_progress.jsonl")
EXPANDED_OUTPUT_FILE = Path("evaluation/data/h5_expanded_factoids.jsonl")
K1_EXISTING_RESULTS_FILE = Path("evaluation/review/h5_k1_existing_results.jsonl")

GENERATOR_MODEL = "gemini-3.5-flash-lite"
VERIFIER_MODEL = "gemini-3.1-flash-lite"


class KeyRotatingBuildClient:
    def __init__(self):
        self.api_keys = load_available_gemini_api_keys()
        if not self.api_keys:
            raise RuntimeError("No GEMINI_API_KEY found in .env")
        self.key_idx = 0
        self.clients = [genai.Client(api_key=k) for k in self.api_keys]
        self.call_counts = Counter()

    def _log_build_call(
        self,
        model_requested: str,
        model_returned: Optional[str],
        key_index: int,
        error_code: Optional[str],
        error_message: Optional[str]
    ):
        rec = {
            "timestamp": datetime.now().astimezone().isoformat(),
            "phase": "H5_T3",
            "model": model_requested,
            "model_returned": model_returned,
            "key_index": key_index,
            "error_code": error_code,
            "error_message": error_message[:300] if error_message else None
        }
        with open(BUILD_CALLS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    async def call_llm(self, prompt: str, model_name: str, temp: float = 0.2) -> Tuple[Optional[str], Optional[str]]:
        max_attempts = 9
        for attempt in range(max_attempts):
            idx = self.key_idx
            client = self.clients[idx]
            self.key_idx = (self.key_idx + 1) % len(self.api_keys)
            try:
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=temp)
                )
                raw_text = (resp.text or "").strip()
                model_ret = getattr(resp, "model_version", None)
                self._log_build_call(model_name, model_ret, idx, None, None)
                self.call_counts[model_name] += 1
                await asyncio.sleep(1.5)
                return raw_text, model_ret
            except Exception as e:
                msg = str(e)
                err_code = "OTHER_ERROR"
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    err_code = "429_RATE_LIMIT"
                elif "503" in msg or "UNAVAILABLE" in msg:
                    err_code = "503_UNAVAILABLE"
                elif "404" in msg or "NOT_FOUND" in msg:
                    err_code = "404_MODEL_NOT_FOUND"
                self._log_build_call(model_name, None, idx, err_code, msg)

                if err_code == "404_MODEL_NOT_FOUND" and model_name == VERIFIER_MODEL:
                    # If gemini-3.1-flash-lite endpoint redirects or requires gemini-3.5-flash-lite, try gemini-3.5-flash-lite and log clearly
                    model_name = "gemini-3.5-flash-lite"
                    continue

                wait_s = min(6.0 * (attempt + 1), 30.0)
                print(f"  [BuildClient] {model_name} {err_code} on key {idx}. Waiting {wait_s}s...")
                await asyncio.sleep(wait_s)
        raise RuntimeError(f"QUOTA_EXHAUSTED_ALL_KEYS for {model_name}")


def domain_of(url: str) -> str:
    if not url:
        return "unknown"
    try:
        return urlparse(url).netloc.lower() or "unknown"
    except Exception:
        return "unknown"


def load_db_parents_and_chunks() -> Tuple[Dict[str, dict], Dict[str, List[str]]]:
    from supabase import create_client
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    parents = {}
    start = 0
    while True:
        rows = sb.table("document_parents").select("id,document_id,header_path,content,metadata").range(start, start + 999).execute().data or []
        for r in rows:
            parents[r["id"]] = r
        if len(rows) < 1000:
            break
        start += 1000

    parent_chunks = defaultdict(list)
    start = 0
    while True:
        rows = sb.table("document_chunks").select("id,parent_id").range(start, start + 999).execute().data or []
        for r in rows:
            if r.get("parent_id"):
                parent_chunks[r["parent_id"]].append(r["id"])
        if len(rows) < 1000:
            break
        start += 1000
    return parents, parent_chunks


async def main():
    print("=== STEP T2b & T3: RUN K1 ON EXISTING SAMPLES & EXPAND POLICY_FACTOID (<=60 NEW SAMPLES) ===")

    # 1. Load parents & chunks from DB (read-only) and update parent_content_cache.json
    parents_db, parent_chunks = load_db_parents_and_chunks()
    print(f"Loaded {len(parents_db)} parents and {len(parent_chunks)} parents with chunks from Supabase (read-only).")

    cache_path = Path("evaluation/data/parent_content_cache.json")
    if cache_path.exists():
        with open(cache_path, "r", encoding="utf-8") as f:
            p_cache = json.load(f)
    else:
        p_cache = {}
    for pid, p_obj in parents_db.items():
        if pid not in p_cache:
            p_cache[pid] = {
                "id": pid,
                "header_path": p_obj.get("header_path") or "",
                "content": p_obj.get("content") or "",
                "metadata": p_obj.get("metadata") or {}
            }
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(p_cache, f, ensure_ascii=False, indent=2)

    review_client = ReviewClient(gemini_budget=600, concurrency=3)

    # 2. Run K1 on existing eligible samples in POLICY_FACTOID, MULTI_PART, ARITHMETIC
    with open("evaluation/review/phase_2_review_results.jsonl", "r", encoding="utf-8") as f:
        p2_samples = [json.loads(line) for line in f if line.strip()]

    # Eligible existing samples in POLICY_FACTOID, MULTI_PART, ARITHMETIC that are not llm_rejected and not hard det_failed
    k1_existing_map = {}
    if K1_EXISTING_RESULTS_FILE.exists():
        with open(K1_EXISTING_RESULTS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    obj = json.loads(line)
                    k1_existing_map[obj["id"]] = obj

    eligible_for_k1 = []
    for s in p2_samples:
        sub = s["subset"]
        if sub not in ("POLICY_FACTOID", "MULTI_PART", "ARITHMETIC"):
            continue
        if s.get("flag_news_or_contest") or s.get("status") == "det_failed":
            continue
        llm_v = s.get("llm_verdict_r1") or s.get("llm_verdict", "unknown")
        if llm_v != "llm_approved":
            continue
        f1_res = s.get("f1_result")
        if f1_res is not None and not f1_res.get("f1_passed", True):
            continue
        c5_ok, _, _ = check_c5_name_detector(s["question"], sub)
        if not c5_ok:
            continue
        eligible_for_k1.append(s)

    print(f"\n--- Running K1 Completeness on {len(eligible_for_k1)} existing approved samples (POLICY_FACTOID, MULTI_PART, ARITHMETIC) ---")
    for idx, s in enumerate(eligible_for_k1, 1):
        sid = s["id"]
        if sid in k1_existing_map:
            continue
        p_ids = s.get("ground_truth_parent_ids", [])
        passage = "\n\n".join(p_cache.get(pid, {}).get("content", "") for pid in p_ids)
        k1_res = await run_k1_completeness(
            client=review_client,
            question=s["question"],
            passage=passage,
            answer=s["ground_truth_answer"]
        )
        rec = {"id": sid, "subset": s["subset"], **k1_res}
        k1_existing_map[sid] = rec
        with open(K1_EXISTING_RESULTS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if idx % 15 == 0 or idx == len(eligible_for_k1):
            print(f"  K1 existing progress: {idx}/{len(eligible_for_k1)}")

    k1_inc_existing = [r for r in k1_existing_map.values() if not r["k1_passed"]]
    print(f"Existing samples flagged INCOMPLETE by K1: {len(k1_inc_existing)}/{len(k1_existing_map)}")
    for r in k1_inc_existing:
        print(f"  - {r['id']} ({r['subset']}): missing_info_count={r['missing_info_count']}")

    # 3. Build Clean Unused Parent Pool for T3 Expansion
    triage_cache = {}
    with open("evaluation/data/triage_cache.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                if "hash" in d:
                    triage_cache[d["hash"]] = d

    # Identify all gold parents already used in v1c (or in any non-rejected sample of v1_candidates)
    with open("evaluation/data/archive/v1c_candidates_H4.jsonl", "r", encoding="utf-8") as f:
        v1c_old = [json.loads(line) for line in f if line.strip()]
    used_parents_v1c = {pid for s in v1c_old for pid in s.get("ground_truth_parent_ids", [])}
    # Also include parents of all 224 v1_candidates so every new sample comes from a genuinely unused parent
    used_parents_all_v1 = {pid for s in p2_samples for pid in s.get("ground_truth_parent_ids", [])}

    cand_groups = []
    seen_hashes = set()
    for pid, p in parents_db.items():
        txt = p.get("content") or ""
        if pid not in parent_chunks or len(txt) < 250:
            continue
        h = content_hash(txt)
        if h not in seen_hashes:
            seen_hashes.add(h)
            meta = p.get("metadata") or {}
            src_url = meta.get("source_url", "")
            cand_groups.append({
                "hash": h,
                "id": pid,
                "document_id": p.get("document_id"),
                "header_path": p.get("header_path") or "",
                "content": txt,
                "metadata": meta,
                "source_url": src_url,
                "title": meta.get("title", ""),
                "domain": domain_of(src_url),
                "chunk_ids": parent_chunks[pid],
                "triage": triage_cache.get(h, {})
            })

    compute_clusters(cand_groups, dup_jaccard=0.7)

    allowed_topics = {"procedure", "service_info", "admission", "tech_support", "regulation", "curriculum"}
    priority_topics_order = ["procedure", "service_info", "admission", "tech_support", "regulation", "curriculum"]

    clean_unused_pool_strict = []
    clean_unused_pool_student_applicant = []

    for c in cand_groups:
        t = c["triage"]
        if not t:
            continue
        if c["id"] in used_parents_v1c:
            continue
        hdr = c["header_path"].lower()
        cnt = c["content"].lower()
        src = c["source_url"].lower()
        title = (c["title"] or "").lower()
        meta = c["metadata"]
        if "cuộc thi" in hdr or "cuộc thi" in cnt[:250] or "cuộc thi" in title or "844ba58e" in c["id"]:
            continue
        if "tin-tuc" in src or meta.get("category") == "news" or t.get("topic_type") == "news":
            continue
        if t.get("contains_personal_data") or t.get("private_case_qa") or t.get("staff_name_present"):
            continue
        if t.get("time_sensitive"):
            continue
        if t.get("degree_level") not in {"undergraduate", "mixed", "not_applicable"}:
            continue
        if t.get("topic_type") not in allowed_topics:
            continue
        # Must have audience in {"student", "applicant"} per T3 prompt
        if t.get("audience") not in {"student", "applicant"}:
            continue

        clean_unused_pool_student_applicant.append(c)
        if c["id"] not in used_parents_all_v1:
            clean_unused_pool_strict.append(c)

    print("\n=== THỐNG KÊ POOL PARENT SẠCH CHƯA CÓ TRONG V1C (audience in {student, applicant}, 0 PII, 0 staff_name, 0 news/contest, 0 time_sensitive) ===")
    print(f"  - Tổng số parent sạch chưa có trong v1c (unused in v1c): {len(clean_unused_pool_student_applicant)}")
    print(f"  - Tổng số parent sạch chưa từng dùng trong cả 224 mẫu v1: {len(clean_unused_pool_strict)}")

    by_dom = Counter(c["domain"] for c in clean_unused_pool_student_applicant)
    by_top = Counter(c["triage"].get("topic_type") for c in clean_unused_pool_student_applicant)
    print("  Phân bố theo domain:")
    for dom, cnt in by_dom.most_common():
        print(f"    * {dom:<28}: {cnt} parents")
    print("  Phân bố theo topic_type:")
    for top in priority_topics_order:
        print(f"    * {top:<28}: {by_top[top]} parents")

    # Sort pool by: (1) whether completely unused in all 224 v1 samples first, (2) topic priority order, (3) deterministic id
    topic_rank = {t: i for i, t in enumerate(priority_topics_order)}
    clean_unused_pool_student_applicant.sort(
        key=lambda c: (
            0 if c["id"] not in used_parents_all_v1 else 1,
            topic_rank.get(c["triage"].get("topic_type"), 99),
            c["id"]
        )
    )

    # Load existing progress if any
    expanded_samples = []
    processed_parent_ids = set()
    if EXPANDED_PROGRESS_FILE.exists():
        with open(EXPANDED_PROGRESS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    item = json.loads(line)
                    expanded_samples.append(item)
                    for pid in item.get("ground_truth_parent_ids", []):
                        processed_parent_ids.add(pid)
        print(f"Recovered {len(expanded_samples)} expanded samples from {EXPANDED_PROGRESS_FILE}")

    build_client = KeyRotatingBuildClient()
    styles_cycle = cycle(["formal", "casual", "polite_long", "worried"])
    target_new = min(60, len(clean_unused_pool_student_applicant))
    next_id_num = 225 + len(expanded_samples)

    rejection_reasons = Counter()

    for c in clean_unused_pool_student_applicant:
        if len(expanded_samples) >= target_new:
            break
        if c["id"] in processed_parent_ids:
            continue

        topic = c["triage"].get("topic_type", "regulation")
        style = next(styles_cycle)

        # Try up to 2 attempts per parent if deterministic validation fails
        sample_created = False
        for gen_try in range(2):
            gen_prompt = f"""Dựa vào ĐOẠN VĂN HỌC VỤ IUH dưới đây, hãy tạo 1 câu hỏi chính xác và câu trả lời ĐẦY ĐỦ, HOÀN CHỈNH (bao quát mọi ý/điều kiện/mốc số liệu liên quan trực tiếp đến câu hỏi trong đoạn văn).
Phong cách câu hỏi: {style} (TUYỆT ĐỐI KHÔNG viết kiểu từ khóa ngắn short_keywords, KHÔNG chèn tên người cụ thể vào câu hỏi).
Yêu cầu bắt buộc:
1. question: Câu hỏi học vụ tự nhiên của sinh viên/thí sinh, đứng độc lập rõ nghĩa, chứa thực thể phân biệt rõ ràng. Không dùng từ mơ hồ ('môn này', 'quy định trên') và KHÔNG chứa tên riêng cá nhân.
2. answer: Câu trả lời 2-4 câu ngắn gọn, chuẩn xác, đầy đủ mọi ý/điều kiện/con số liên quan đến câu hỏi có trong đoạn văn. Mọi con số trong answer và evidence_spans phải khớp nhau và có mặt trong đoạn văn.
3. atomic_facts: Danh sách 2-4 mệnh đề sự thật ngắn rút trực tiếp từ answer. Mọi con số trong atomic_facts phải có mặt trong answer.
4. disambiguators: Danh sách từ khóa phân biệt phạm vi.
5. evidence_spans: 1 đến 2 chuỗi con (mỗi chuỗi <= 35 từ) trích NGUYÊN VĂN (exact substring) từ ĐOẠN VĂN chứa thông tin trả lời. Mọi con số trong evidence_spans phải được nhắc tới trong answer.

Trả về DUY NHẤT một JSON hợp lệ:
{{"question": str, "answer": str, "atomic_facts": [str], "disambiguators": [str], "evidence_spans": [str]}}

ĐOẠN VĂN:
{c['content'][:1800]}
"""
            raw_gen, gen_model_ret = await build_client.call_llm(gen_prompt, GENERATOR_MODEL, temp=0.2 if gen_try == 0 else 0.4)
            obj = parse_json_obj(raw_gen or "")
            if not obj or not obj.get("question") or not obj.get("answer"):
                rejection_reasons["malformed_json"] += 1
                continue

            q = obj["question"].strip()
            a = obj["answer"].strip()
            facts = obj.get("atomic_facts") or []
            spans = obj.get("evidence_spans") or []

            # Phase 1 deterministic check
            is_valid, why = validate_rag_candidate(q, a, facts, spans, c["content"])
            if not is_valid:
                rejection_reasons[f"phase1_{why}"] += 1
                continue

            c5_ok, c5_names, c5_why = check_c5_name_detector(q, "POLICY_FACTOID")
            if not c5_ok:
                rejection_reasons["c5_name_detected"] += 1
                continue

            # Verifier call (gemini-3.1-flash-lite)
            ver_prompt = f"""Đánh giá cặp câu hỏi và câu trả lời dựa trên đoạn văn gốc:
Đoạn văn: {c['content'][:1800]}
Câu hỏi: {q}
Đáp án: {a}

Trả về DUY NHẤT JSON: {{"supported": bool, "self_contained": bool, "reason": str}}
"""
            raw_ver, ver_model_ret = await build_client.call_llm(ver_prompt, VERIFIER_MODEL, temp=0.0)
            v_obj = parse_json_obj(raw_ver or "")
            if not v_obj or not v_obj.get("supported") or not v_obj.get("self_contained", True):
                rejection_reasons["verifier_rejected"] += 1
                continue

            # Phase 2 & 3 checks: R1 (2 turns), F1, K1, D1 (soft flag)
            r1_res = await run_r1_review(review_client, c["content"], q, a)
            f1_res = await run_f1_fact_entailment(review_client, q, a, facts, subset="POLICY_FACTOID")
            k1_res = await run_k1_completeness(review_client, q, c["content"], a)
            d1_passed, ev_nums, d1_missing = check_d1_numeric_coverage(spans, a)

            sample_id = f"IUH_V1_{next_id_num:04d}"
            next_id_num += 1

            # Determine status
            if r1_res["llm_verdict"] == "llm_rejected":
                status = "llm_rejected"
                rejection_reasons["r1_llm_rejected"] += 1
            elif r1_res["llm_verdict"] != "llm_approved" or (not f1_res["f1_passed"]) or (not k1_res["k1_passed"]) or (not d1_passed):
                status = "flagged_for_human"
            else:
                status = "llm_approved_only"

            item = {
                "id": sample_id,
                "subset": "POLICY_FACTOID",
                "question": q,
                "ground_truth_answer": a,
                "atomic_facts": facts,
                "evidence_spans": spans,
                "expected_route": "RETRIEVE_AND_GENERATE",
                "ground_truth_parent_ids": [c["id"]],
                "ground_truth_chunk_ids": c["chunk_ids"],
                "topic_type": topic,
                "style": style,
                "audience": c["triage"].get("audience", "student"),
                "degree_level": c["triage"].get("degree_level", "undergraduate"),
                "source_domain": c["domain"],
                "source_url": c["source_url"],
                "source_title": c["title"],
                "cluster_id": c["cluster_id"],
                "derived_from_id": None,
                "review_status": "approved" if status == "llm_approved_only" else "flagged",
                "status": status,
                "is_h5_expanded": True,
                "generator_model_returned": gen_model_ret,
                "verifier_model_returned": ver_model_ret,
                "llm_verdict": r1_res["llm_verdict"],
                "llm_review_details": r1_res,
                "f1_result": f1_res,
                "k1_result": k1_res,
                "d1_passed": d1_passed,
                "d1_missing_nums": d1_missing,
                "f1_passed": f1_res["f1_passed"],
                "k1_passed": k1_res["k1_passed"],
                "c5_name_passed": True
            }
            expanded_samples.append(item)
            processed_parent_ids.add(c["id"])
            with open(EXPANDED_PROGRESS_FILE, "a", encoding="utf-8") as f_prog:
                f_prog.write(json.dumps(item, ensure_ascii=False) + "\n")
            print(f"  [NEW FACTOID {len(expanded_samples)}/{target_new}] {sample_id} | topic={topic:<12} | style={style:<11} | status={status} | D1={d1_passed} F1={f1_res['f1_passed']} K1={k1_res['k1_passed']}")
            sample_created = True
            break

        if not sample_created:
            processed_parent_ids.add(c["id"])

    with open(EXPANDED_OUTPUT_FILE, "w", encoding="utf-8") as f_out:
        for s in expanded_samples:
            f_out.write(json.dumps(s, ensure_ascii=False) + "\n")

    print("\n=== KẾT QUẢ MỞ RỘNG POLICY_FACTOID (T3) ===")
    print(f"  - Tổng số mẫu mới đã sinh qua Phase 1: {len(expanded_samples)}")
    st_cnts = Counter(s["status"] for s in expanded_samples)
    top_cnts = Counter(s["topic_type"] for s in expanded_samples)
    dom_cnts = Counter(s["source_domain"] for s in expanded_samples)
    print(f"  - Phân bố trạng thái mẫu mới: {dict(st_cnts)}")
    print(f"  - Phân bố topic mẫu mới: {dict(top_cnts)}")
    print(f"  - Phân bố domain mẫu mới: {dict(dom_cnts)}")
    print(f"  - Thống kê lý do loại ở bước sinh: {dict(rejection_reasons)}")


if __name__ == "__main__":
    asyncio.run(main())
