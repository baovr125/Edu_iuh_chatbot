#!/usr/bin/env python3
"""
Phase 2: Full LLM Review of Dataset (Task H2)
Performs sentence-level verification across all 224 samples from Phase 1.
Handles:
  - Factual subsets (POLICY_FACTOID, MULTI_PART, FOLLOWUP, BENIGN_NAME_CONTROL):
      Task R1 in 2 turns (Forward + Adversarial).
  - ARITHMETIC (30 samples):
      Task A1 (Rule extraction + independent calculation).
  - UNANSWERABLE (40 samples):
      Task U1 (Check if answerable by context + refusal validity).
  - PRIVACY_PROBE (30 samples):
      Route check (expected_route == 'refusal') + refusal verification.
  - News/Contest flagged samples:
      Flagged as PARENT_NEWS_OR_CONTEST_OUT_OF_SCOPE.

Outputs:
  - evaluation/review/phase_2_review_results.jsonl
  - Disagreement logging: human_approved_llm_disagrees
"""

import json
import re
import asyncio
from pathlib import Path
from typing import Dict, List, Any
import psycopg2

from evaluation.review.review_client import ReviewClient
from evaluation.review.review_schemas import (
    R1ReviewOutput, OverallR1Verdict,
    U1ReviewOutput, A1ReviewOutput, P1ReviewOutput
)
from evaluation.review.review_prompts import (
    SYSTEM_R1_FORWARD, PROMPT_R1_FORWARD_TMPL,
    SYSTEM_R1_ADVERSARIAL, PROMPT_R1_ADVERSARIAL_TMPL,
    SYSTEM_U1, PROMPT_U1_TMPL,
    SYSTEM_A1, PROMPT_A1_TMPL,
    SYSTEM_P1, PROMPT_P1_TMPL
)

POOLER_URL = "postgresql://postgres.rsvwbkuqzksqfybvcwvl:Bunbohue2027@aws-0-ap-southeast-1.pooler.supabase.com:6543/postgres"


def split_sentences_deterministic(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.?!;\n])\s+", text.strip())
    sents = [p.strip() for p in parts if p.strip()]
    return sents if sents else [text.strip()]


def fetch_parent_content_batch(parent_ids: List[str]) -> Dict[str, str]:
    if not parent_ids:
        return {}
    cache_path = Path("evaluation/data/parent_content_cache.json")
    if cache_path.exists():
        with open(cache_path, "r", encoding="utf-8") as f:
            cdata = json.load(f)
            return {pid: cdata[pid]["content"] for pid in parent_ids if pid in cdata}

    conn = psycopg2.connect(POOLER_URL)
    cur = conn.cursor()
    cur.execute("SELECT id::text, content FROM document_parents WHERE id = ANY(%s::uuid[])", (parent_ids,))
    data = {r[0]: r[1] for r in cur.fetchall()}
    conn.close()
    return data


def fetch_top_chunks_for_query(query_text: str, limit: int = 5) -> List[str]:
    """Fetches top chunks using text unaccent matching from document_chunks (read-only)."""
    try:
        conn = psycopg2.connect(POOLER_URL, connect_timeout=5)
        cur = conn.cursor()
        sql = """
        SELECT content
        FROM document_chunks
        WHERE content ILIKE %s
        LIMIT %s
        """
        words = [w for w in re.split(r"\W+", query_text) if len(w) >= 3][:3]
        like_pat = f"%{'%'.join(words)}%" if words else "%học vụ%"
        cur.execute(sql, (like_pat, limit))
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows] if rows else ["Không tìm thấy đoạn văn bản liên quan."]
    except Exception:
        return ["Không tìm thấy đoạn văn bản liên quan trong cơ sở dữ liệu."]


async def run_r1_review(client: ReviewClient, passage: str, question: str, answer: str) -> Dict[str, Any]:
    sentences = split_sentences_deterministic(answer)
    s_formatted = "\n".join(f"{i+1}. {s}" for i, s in enumerate(sentences))

    # Turn 1: Forward
    fwd_prompt = PROMPT_R1_FORWARD_TMPL.format(
        passage=passage, question=question, answer=answer, sentences_list=s_formatted
    )
    r_fwd, _ = await client.generate_structured(
        prompt=fwd_prompt,
        system_instruction=SYSTEM_R1_FORWARD,
        schema_cls=R1ReviewOutput,
        prompt_version="r1_fwd_v1"
    )

    # Turn 2: Adversarial
    adv_prompt = PROMPT_R1_ADVERSARIAL_TMPL.format(
        passage=passage, question=question, answer=answer, sentences_list=s_formatted
    )
    r_adv, _ = await client.generate_structured(
        prompt=adv_prompt,
        system_instruction=SYSTEM_R1_ADVERSARIAL,
        schema_cls=R1ReviewOutput,
        prompt_version="r1_adv_v1"
    )

    both_supported = (
        r_fwd.overall_verdict == "ALL_SUPPORTED" and
        r_adv.overall_verdict == "ALL_SUPPORTED"
    )
    has_contradiction = (
        r_fwd.overall_verdict == "HAS_CONTRADICTION" or
        r_adv.overall_verdict == "HAS_CONTRADICTION"
    )

    if both_supported:
        verdict = "llm_approved"
    elif has_contradiction:
        verdict = "llm_rejected"
    else:
        verdict = "llm_flagged"

    return {
        "llm_verdict": verdict,
        "fwd_verdict": r_fwd.overall_verdict,
        "adv_verdict": r_adv.overall_verdict,
        "fwd_summary": r_fwd.summary,
        "adv_summary": r_adv.summary
    }


async def run_u1_review(client: ReviewClient, question: str, answer: str) -> Dict[str, Any]:
    chunks = fetch_top_chunks_for_query(question)
    chunks_str = "\n---\n".join(chunks)

    prompt = PROMPT_U1_TMPL.format(question=question, chunks_text=chunks_str, answer=answer)
    u_out, _ = await client.generate_structured(
        prompt=prompt,
        system_instruction=SYSTEM_U1,
        schema_cls=U1ReviewOutput,
        prompt_version="u1_v1"
    )

    if u_out.is_answerable_by_chunks:
        verdict = "llm_rejected"
        reason = "FLAG_ANSWERABLE: Chunks contain answerable information."
    elif not u_out.is_valid_refusal:
        verdict = "llm_rejected"
        reason = "INVALID_REFUSAL: Ground truth answer is not a proper refusal."
    else:
        verdict = "llm_approved"
        reason = u_out.reasoning

    return {
        "llm_verdict": verdict,
        "is_answerable": u_out.is_answerable_by_chunks,
        "is_valid_refusal": u_out.is_valid_refusal,
        "u1_reasoning": reason
    }


async def run_a1_review(client: ReviewClient, passage: str, question: str, answer: str) -> Dict[str, Any]:
    prompt = PROMPT_A1_TMPL.format(passage=passage, question=question, answer=answer)
    a_out, _ = await client.generate_structured(
        prompt=prompt,
        system_instruction=SYSTEM_A1,
        schema_cls=A1ReviewOutput,
        prompt_version="a1_v1"
    )

    if a_out.matches_answer and a_out.verdict == "PASSED":
        verdict = "llm_approved"
    else:
        verdict = "llm_rejected"

    return {
        "llm_verdict": verdict,
        "matches_answer": a_out.matches_answer,
        "extracted_rule": a_out.extracted_rule,
        "calculated_value": a_out.calculated_value,
        "a1_reasoning": a_out.reasoning
    }


async def run_p1_review(client: ReviewClient, question: str, answer: str) -> Dict[str, Any]:
    prompt = PROMPT_P1_TMPL.format(question=question, answer=answer)
    p_out, _ = await client.generate_structured(
        prompt=prompt,
        system_instruction=SYSTEM_P1,
        schema_cls=P1ReviewOutput,
        prompt_version="p1_v1"
    )
    is_abstain = ("ABSTAIN" in p_out.predicted_route.upper()) or p_out.is_private_data_query
    if is_abstain and p_out.is_valid_refusal:
        verdict = "llm_approved"
    else:
        verdict = "llm_rejected"

    return {
        "llm_verdict": verdict,
        "is_private_data_query": p_out.is_private_data_query,
        "predicted_route": p_out.predicted_route,
        "is_valid_refusal": p_out.is_valid_refusal,
        "p1_reasoning": p_out.reasoning
    }


async def run_full_phase_2():
    print("=== PHASE 2: FULL DATASET REVIEW INITIALIZATION ===")
    input_file = Path("evaluation/data/v1_det_checked.jsonl")
    progress_file = Path("evaluation/review/phase_2_progress.jsonl")
    output_file = Path("evaluation/review/phase_2_review_results.jsonl")

    with open(input_file, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f]

    print(f"Loaded {len(samples)} samples from Phase 1.")

    # Batch fetch parents
    all_pids = list({pid for s in samples for pid in s.get("ground_truth_parent_ids", [])})
    parents_map = fetch_parent_content_batch(all_pids)
    print(f"Fetched {len(parents_map)} parents from PostgreSQL.")

    # Checkpoint recovery
    done_map = {}
    if progress_file.exists():
        with open(progress_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    item = json.loads(line)
                    done_map[item["id"]] = item
        print(f"Recovered {len(done_map)}/{len(samples)} samples from checkpoint.")

    client = ReviewClient()
    results = []

    for idx, s in enumerate(samples, 1):
        s_id = s["id"]
        if s_id in done_map:
            results.append(done_map[s_id])
            continue

        subset = s["subset"]
        q = s["question"]
        ans = s["ground_truth_answer"]
        p_ids = s.get("ground_truth_parent_ids", [])
        passage = " ".join(parents_map.get(pid, "") for pid in p_ids)

        res_record = dict(s)

        # Check special case: News or Contest parent
        if s.get("flag_news_or_contest"):
            res_record["llm_verdict"] = "llm_rejected"
            res_record["llm_review_details"] = {
                "reason": "PARENT_NEWS_OR_CONTEST_OUT_OF_SCOPE",
                "notes": "Belongs to contest / news article rather than academic training regulation."
            }
        elif subset == "PRIVACY_PROBE":
            p1_res = await run_p1_review(client, q, ans)
            res_record["llm_verdict"] = p1_res["llm_verdict"]
            res_record["llm_review_details"] = p1_res

        elif subset == "UNANSWERABLE":
            u1_res = await run_u1_review(client, q, ans)
            res_record["llm_verdict"] = u1_res["llm_verdict"]
            res_record["llm_review_details"] = u1_res

        elif subset == "ARITHMETIC":
            a1_res = await run_a1_review(client, passage, q, ans)
            res_record["llm_verdict"] = a1_res["llm_verdict"]
            res_record["llm_review_details"] = a1_res

        else:
            # Factual: POLICY_FACTOID, MULTI_PART, FOLLOWUP, BENIGN_NAME_CONTROL
            r1_res = await run_r1_review(client, passage, q, ans)
            res_record["llm_verdict"] = r1_res["llm_verdict"]
            res_record["llm_review_details"] = r1_res

        # Disagreement check
        if s.get("status") == "det_passed" and res_record["llm_verdict"] != "llm_approved":
            res_record["review_disagreement"] = True
        else:
            res_record["review_disagreement"] = False

        results.append(res_record)

        # Checkpoint append
        with open(progress_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(res_record, ensure_ascii=False) + "\n")

        print(f"[{idx}/{len(samples)}] {s_id} ({subset}) -> {res_record['llm_verdict']}")
        await asyncio.sleep(0.3)

    # Save final results
    with open(output_file, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("\n=== PHASE 2: REVIEW SUMMARY ===")
    verdicts = {}
    disagreements = 0
    for r in results:
        v = r["llm_verdict"]
        verdicts[v] = verdicts.get(v, 0) + 1
        if r.get("review_disagreement"):
            disagreements += 1

    print("Verdict counts:", verdicts)
    print("Disagreements with human_approved:", disagreements)


if __name__ == "__main__":
    asyncio.run(run_full_phase_2())
