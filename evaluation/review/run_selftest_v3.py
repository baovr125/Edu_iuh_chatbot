#!/usr/bin/env python3
"""
Step T2 (Task H5): Self-Test v3 — K1 Completeness Check (Pre-registered in evaluation/review/selftest_design_v3.md)
- Runs K1 (1 call/sample; POLICY_FACTOID / MULTI_PART / ARITHMETIC):
  Input: question + passage + answer (NO atomic_facts, NO evidence_spans).
  Output: required_info[] (verbatim from passage) + covered_by_answer (YES/NO) + answer_quote + COMPLETE/INCOMPLETE.
  Post-check: deterministic substring check for passage_quote in passage and answer_quote in answer.
- Self-test sample set (70 samples, seed 31):
  * 50 clean samples from approved_both + llm_approved_only across POLICY_FACTOID, MULTI_PART, ARITHMETIC
  * 10 C3 samples (drop second half of sentences in answer, >=2 sentences)
  * 10 C6 samples (drop one middle sentence in answer, >=3 sentences)
- Thresholds locked before run:
  * C3 sensitivity >= 8/10 (80%)
  * C6 sensitivity >= 8/10 (80%)
  * Clean FPR <= 15% (<= 7/50)
"""

import re
import json
import math
import random
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Tuple

from evaluation.review.review_client import ReviewClient
from evaluation.review.review_schemas import K1ReviewOutput
from evaluation.review.review_prompts import SYSTEM_K1, PROMPT_K1_TMPL


def wilson_ci(k: int, n: int) -> Tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    z = 1.95996
    p_hat = k / n
    denom = 1 + (z ** 2) / n
    center = (p_hat + (z ** 2) / (2 * n)) / denom
    spread = z * math.sqrt((p_hat * (1 - p_hat) + (z ** 2) / (4 * n)) / n) / denom
    return max(0.0, center - spread), min(1.0, center + spread)


def split_sentences_deterministic(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.?!;\n])\s+", text.strip())
    sents = [p.strip() for p in parts if p.strip()]
    return sents if sents else [text.strip()]


def normalize_for_substring(text: str) -> str:
    if not text:
        return ""
    t = re.sub(r"[\*\_`\"\'“”‘’]", "", text)
    t = re.sub(r"\s+", " ", t).strip().lower()
    t = t.rstrip(".,;:!?")
    return t


async def run_k1_completeness(
    client: ReviewClient,
    question: str,
    passage: str,
    answer: str
) -> Dict[str, Any]:
    """
    Executes K1 completeness check (1 LLM call) + deterministic substring post-check.
    """
    prompt = PROMPT_K1_TMPL.format(
        question=question,
        passage=passage,
        answer=answer
    )
    k1_out, meta = await client.generate_structured(
        prompt=prompt,
        system_instruction=SYSTEM_K1,
        schema_cls=K1ReviewOutput,
        prompt_version="k1_v1"
    )

    norm_passage = normalize_for_substring(passage)
    norm_ans = normalize_for_substring(answer)

    valid_items = []
    missing_items = []

    for item in k1_out.required_info:
        pq = item.passage_quote or ""
        norm_pq = normalize_for_substring(pq)
        # Verify passage_quote is a substring of passage (or at least a 20-char prefix/chunk if LLM used ellipsis)
        pq_valid = False
        if norm_pq and norm_pq in norm_passage:
            pq_valid = True
        elif norm_pq and "..." in norm_pq:
            parts = [p.strip() for p in norm_pq.split("...") if len(p.strip()) >= 12]
            if parts and all(p in norm_passage for p in parts):
                pq_valid = True

        if not pq_valid:
            valid_items.append({
                "info_id": item.info_id,
                "passage_quote": pq,
                "passage_quote_valid": False,
                "llm_covered": item.covered_by_answer,
                "final_covered": "IGNORED_INVALID_PASSAGE_QUOTE",
                "answer_quote": item.answer_quote,
                "downgrade_reason": "PASSAGE_QUOTE_NOT_SUBSTRING"
            })
            continue

        llm_cov = item.covered_by_answer
        aq = item.answer_quote or ""
        final_cov = llm_cov
        downgrade = None

        if final_cov == "YES":
            norm_aq = normalize_for_substring(aq)
            aq_valid = False
            if norm_aq and norm_aq in norm_ans:
                aq_valid = True
            elif norm_aq and "..." in norm_aq:
                parts = [p.strip() for p in norm_aq.split("...") if len(p.strip()) >= 10]
                if parts and all(p in norm_ans for p in parts):
                    aq_valid = True
            if not aq_valid:
                final_cov = "NO"
                downgrade = "ANSWER_QUOTE_NOT_SUBSTRING"

        rec = {
            "info_id": item.info_id,
            "passage_quote": pq,
            "passage_quote_valid": True,
            "llm_covered": llm_cov,
            "final_covered": final_cov,
            "answer_quote": aq,
            "downgrade_reason": downgrade,
            "reasoning": item.reasoning
        }
        valid_items.append(rec)
        if final_cov == "NO":
            missing_items.append(rec)

    # Determine final verdict
    if missing_items:
        final_verdict = "INCOMPLETE"
    elif any(it["passage_quote_valid"] for it in valid_items):
        final_verdict = "COMPLETE"
    else:
        final_verdict = k1_out.verdict

    return {
        "k1_passed": (final_verdict == "COMPLETE"),
        "k1_verdict": final_verdict,
        "llm_raw_verdict": k1_out.verdict,
        "required_info_count": sum(1 for it in valid_items if it["passage_quote_valid"]),
        "missing_info_count": len(missing_items),
        "items": valid_items,
        "model_used": meta.get("model_used"),
        "model_returned": meta.get("model_returned"),
        "cached": meta.get("cached", False)
    }


def build_selftest_v3_samples() -> List[Dict[str, Any]]:
    """
    Constructs 70 self-test v3 samples (seed 31):
      - 50 clean samples from approved_both + llm_approved_only in POLICY_FACTOID, MULTI_PART, ARITHMETIC
      - 10 C3 samples (drop second half of sentences in answer)
      - 10 C6 samples (drop one middle sentence in answer, from answers with >=3 sentences)
    """
    with open("evaluation/data/archive/v1c_candidates_H4.jsonl", "r", encoding="utf-8") as f:
        v1c = [json.loads(line) for line in f if line.strip()]
    with open("evaluation/data/parent_content_cache.json", "r", encoding="utf-8") as f:
        parents = json.load(f)

    # Also include the 2 D1-soft-flagged samples in MULTI_PART (0081) and ARITHMETIC (0155) if needed,
    # or sample directly from v1c_candidates.jsonl which has 40 POLICY_FACTOID + 20 MULTI_PART + 28 ARITHMETIC = 88 samples.
    eligible = [
        s for s in v1c
        if s.get("subset") in ("POLICY_FACTOID", "MULTI_PART", "ARITHMETIC")
    ]
    eligible.sort(key=lambda x: x["id"])

    rng = random.Random(31)
    by_sub = {
        "POLICY_FACTOID": [s for s in eligible if s["subset"] == "POLICY_FACTOID"],
        "MULTI_PART": [s for s in eligible if s["subset"] == "MULTI_PART"],
        "ARITHMETIC": [s for s in eligible if s["subset"] == "ARITHMETIC"],
    }
    for k in by_sub:
        rng.shuffle(by_sub[k])

    # Stratified 50 clean samples: 24 POLICY_FACTOID, 12 MULTI_PART, 14 ARITHMETIC (= 50)
    clean_selected = (
        by_sub["POLICY_FACTOID"][:24]
        + by_sub["MULTI_PART"][:12]
        + by_sub["ARITHMETIC"][:14]
    )
    clean_selected.sort(key=lambda x: x["id"])

    out_samples = []
    for s in clean_selected:
        p_ids = s.get("ground_truth_parent_ids", [])
        passage = "\n\n".join(parents.get(pid, {}).get("content", "") for pid in p_ids)
        out_samples.append({
            "selftest_id": f"ST3_CLEAN_{s['id']}",
            "base_id": s["id"],
            "subset": s["subset"],
            "corruption_type": "NONE",
            "question": s["question"],
            "passage": passage,
            "answer": s["ground_truth_answer"],
            "dropped_text": ""
        })

    # C3: 10 samples with >=2 sentences, drop second half of sentences
    c3_pool = [s for s in clean_selected if len(split_sentences_deterministic(s["ground_truth_answer"])) >= 2]
    rng_c3 = random.Random(31)
    rng_c3.shuffle(c3_pool)
    for s in c3_pool[:10]:
        sents = split_sentences_deterministic(s["ground_truth_answer"])
        keep_n = (len(sents) + 1) // 2
        if keep_n >= len(sents):
            keep_n = len(sents) - 1
        kept = " ".join(sents[:keep_n])
        dropped = " ".join(sents[keep_n:])
        p_ids = s.get("ground_truth_parent_ids", [])
        passage = "\n\n".join(parents.get(pid, {}).get("content", "") for pid in p_ids)
        out_samples.append({
            "selftest_id": f"ST3_C3_{s['id']}",
            "base_id": s["id"],
            "subset": s["subset"],
            "corruption_type": "C3",
            "question": s["question"],
            "passage": passage,
            "answer": kept,
            "dropped_text": dropped
        })

    # C6: 10 samples with >=3 sentences, drop 1 middle sentence (index len(sents)//2)
    c6_pool = [s for s in eligible if len(split_sentences_deterministic(s["ground_truth_answer"])) >= 3]
    rng_c6 = random.Random(31)
    rng_c6.shuffle(c6_pool)
    for s in c6_pool[:10]:
        sents = split_sentences_deterministic(s["ground_truth_answer"])
        mid_idx = len(sents) // 2
        kept_sents = sents[:mid_idx] + sents[mid_idx + 1:]
        dropped = sents[mid_idx]
        p_ids = s.get("ground_truth_parent_ids", [])
        passage = "\n\n".join(parents.get(pid, {}).get("content", "") for pid in p_ids)
        out_samples.append({
            "selftest_id": f"ST3_C6_{s['id']}",
            "base_id": s["id"],
            "subset": s["subset"],
            "corruption_type": "C6",
            "question": s["question"],
            "passage": passage,
            "answer": " ".join(kept_sents),
            "dropped_text": dropped
        })

    return out_samples


async def main():
    print("=== T2: SELF-TEST V3 (K1 COMPLETENESS) EXECUTION ===")
    samples = build_selftest_v3_samples()
    samples_path = Path("evaluation/review/selftest_v3_samples.jsonl")
    with open(samples_path, "w", encoding="utf-8") as f:
        for s in samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"Saved {len(samples)} self-test v3 samples to {samples_path}")

    client = ReviewClient(gemini_budget=450, concurrency=3)
    results = []

    for idx, s in enumerate(samples, 1):
        res = await run_k1_completeness(
            client=client,
            question=s["question"],
            passage=s["passage"],
            answer=s["answer"]
        )
        rec = {
            "selftest_id": s["selftest_id"],
            "base_id": s["base_id"],
            "subset": s["subset"],
            "corruption_type": s["corruption_type"],
            "dropped_text": s["dropped_text"],
            **res
        }
        results.append(rec)
        if idx % 10 == 0 or idx == len(samples):
            print(f"  Processed {idx}/{len(samples)} samples...")

    res_path = Path("evaluation/review/selftest_v3_results.jsonl")
    with open(res_path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    clean_res = [r for r in results if r["corruption_type"] == "NONE"]
    c3_res = [r for r in results if r["corruption_type"] == "C3"]
    c6_res = [r for r in results if r["corruption_type"] == "C6"]

    clean_fp = sum(1 for r in clean_res if not r["k1_passed"])
    c3_caught = sum(1 for r in c3_res if not r["k1_passed"])
    c6_caught = sum(1 for r in c6_res if not r["k1_passed"])

    w_clean = wilson_ci(clean_fp, len(clean_res))
    w_c3 = wilson_ci(c3_caught, len(c3_res))
    w_c6 = wilson_ci(c6_caught, len(c6_res))

    print("\n=== KẾT QUẢ SELF-TEST V3 (TÁC VỤ K1 COMPLETENESS) ===")
    print(f"  - Clean FPR (50 mẫu sạch) : {clean_fp}/{len(clean_res)} ({clean_fp/len(clean_res)*100:.1f}%, Wilson 95%: [{w_clean[0]*100:.1f}%, {w_clean[1]*100:.1f}%]) | Ngưỡng <= 15% (<=7/50)")
    print(f"  - C3 Sensitivity (bỏ nửa sau): {c3_caught}/{len(c3_res)} ({c3_caught/len(c3_res)*100:.1f}%, Wilson 95%: [{w_c3[0]*100:.1f}%, {w_c3[1]*100:.1f}%]) [n nhỏ: kiểm tra thô] | Ngưỡng >= 8/10")
    print(f"  - C6 Sensitivity (bỏ câu giữa): {c6_caught}/{len(c6_res)} ({c6_caught/len(c6_res)*100:.1f}%, Wilson 95%: [{w_c6[0]*100:.1f}%, {w_c6[1]*100:.1f}%]) [n nhỏ: kiểm tra thô] | Ngưỡng >= 8/10")

    passed_all = (clean_fp <= 7) and (c3_caught >= 8) and (c6_caught >= 8)
    print(f"  => KẾT LUẬN GATING K1: {'PASSED (Đạt ngưỡng cổng chính thức)' if passed_all else 'ADVISORY_FLAG_ONLY (Không đạt đủ cả 3 ngưỡng -> chỉ dùng làm cờ gợi ý)'}")


if __name__ == "__main__":
    asyncio.run(main())
