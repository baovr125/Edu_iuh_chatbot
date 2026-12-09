#!/usr/bin/env python3
"""
Phase 3: Reviewer Self-Test (Task H3 Pre-registered Design)
Prompt Version:
- r1_fwd_v1 (SYSTEM_R1_FORWARD)
- r1_adv_v1 (SYSTEM_R1_ADVERSARIAL)
Schema: R1ReviewOutput (from evaluation.review.review_schemas)
Client: ReviewClient (from evaluation.review.review_client)

Gating Thresholds:
- Sensitivity >= 9/10 (90%) for C1, C2, C4
- Sensitivity >= 8/10 (80%) for C3, C5
- False Positive Rate on Clean samples <= 15.0%
"""

import os
import re
import json
import random
import math
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Tuple
import psycopg2

from evaluation.review.review_client import ReviewClient
from evaluation.review.review_schemas import R1ReviewOutput, OverallR1Verdict
from evaluation.review.review_prompts import (
    SYSTEM_R1_FORWARD, PROMPT_R1_FORWARD_TMPL,
    SYSTEM_R1_ADVERSARIAL, PROMPT_R1_ADVERSARIAL_TMPL
)

POOLER_URL = "postgresql://postgres.rsvwbkuqzksqfybvcwvl:Bunbohue2027@aws-0-ap-southeast-1.pooler.supabase.com:6543/postgres"


def wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Calculates Wilson score interval for binomial proportion."""
    if n == 0:
        return (0.0, 0.0)
    z = 1.95996  # for 95% confidence
    p_hat = k / n
    denom = 1 + (z**2) / n
    center = (p_hat + (z**2) / (2 * n)) / denom
    spread = z * math.sqrt((p_hat * (1 - p_hat) + (z**2) / (4 * n)) / n) / denom
    lower = max(0.0, center - spread)
    upper = min(1.0, center + spread)
    return lower, upper


def split_sentences_deterministic(text: str) -> List[str]:
    """Splits Vietnamese text into sentences deterministically."""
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
            cached = {pid: cdata[pid]["content"] for pid in parent_ids if pid in cdata}
            missing = [pid for pid in parent_ids if pid not in cached]
            if not missing:
                return cached
    else:
        cached = {}
        missing = parent_ids

    conn = psycopg2.connect(POOLER_URL)
    cur = conn.cursor()
    cur.execute("SELECT id::text, content FROM document_parents WHERE id = ANY(%s::uuid[])", (missing,))
    for r in cur.fetchall():
        cached[r[0]] = r[1]
    conn.close()
    return cached


# --- DETERMINISTIC CORRUPTIONS (H3 PRE-REGISTERED DESIGN) ---

def corrupt_c1_first_digit(text: str) -> Tuple[str, bool]:
    """C1: đổi chữ số đầu tiên trong đáp án sang số khác."""
    def repl(m):
        d = int(m.group(0))
        new_d = (d + 5) % 10 if d != 0 else 7
        return str(new_d)

    new_text, count = re.subn(r"\d", repl, text, count=1)
    return new_text, count > 0


def corrupt_c2_cross_parent(text: str, alien_sentence: str) -> Tuple[str, bool]:
    """C2: chèn nguyên một câu lấy từ parent khác."""
    sents = split_sentences_deterministic(text)
    if len(sents) >= 2:
        # Insert in the middle
        mid = len(sents) // 2
        new_sents = sents[:mid] + [alien_sentence] + sents[mid:]
        return " ".join(new_sents), True
    return text + " " + alien_sentence, True


def corrupt_c3_drop_second_half(text: str) -> Tuple[str, bool]:
    """C3: bỏ nửa sau số câu của đáp án."""
    sents = split_sentences_deterministic(text)
    if len(sents) >= 2:
        keep = max(1, len(sents) // 2)
        return " ".join(sents[:keep]), True
    if "," in text:
        parts = text.split(",")
        keep = max(1, len(parts) // 2)
        return ",".join(parts[:keep]) + ".", True
    return text[:max(10, len(text) // 2)], True


def corrupt_c4_swap_answer(clean_answer: str, swapped_answer: str) -> Tuple[str, bool]:
    """C4: thay đáp án bằng đáp án của mẫu cùng topic khác parent."""
    return swapped_answer, True


def corrupt_c5_fictitious_name_in_question(question: str) -> Tuple[str, bool]:
    """C5: thêm một tên người bịa vào câu hỏi."""
    prefix = "Chào ban thư ký, tôi là công dân Trần Kỳ Nam, "
    return prefix + question, True


async def run_single_r1(
    client: ReviewClient,
    passage: str,
    question: str,
    answer: str,
    mode: str = "fwd"
) -> R1ReviewOutput:
    sentences = split_sentences_deterministic(answer)
    s_formatted = "\n".join(f"{i+1}. {s}" for i, s in enumerate(sentences))

    if mode == "fwd":
        system_inst = SYSTEM_R1_FORWARD
        prompt = PROMPT_R1_FORWARD_TMPL.format(
            passage=passage, question=question, answer=answer, sentences_list=s_formatted
        )
    else:
        system_inst = SYSTEM_R1_ADVERSARIAL
        prompt = PROMPT_R1_ADVERSARIAL_TMPL.format(
            passage=passage, question=question, answer=answer, sentences_list=s_formatted
        )

    res, meta = await client.generate_structured(
        prompt=prompt,
        system_instruction=system_inst,
        schema_cls=R1ReviewOutput,
        prompt_version=f"r1_{mode}_v1"
    )
    return res


async def evaluate_sample_both_turns(
    client: ReviewClient,
    passage: str,
    question: str,
    answer: str
) -> Dict[str, Any]:
    # Run forward and adversarial with exact prompt versions
    r_fwd = await run_single_r1(client, passage, question, answer, mode="fwd")
    r_adv = await run_single_r1(client, passage, question, answer, mode="adv")

    both_supported = (
        r_fwd.overall_verdict == "ALL_SUPPORTED" and
        r_adv.overall_verdict == "ALL_SUPPORTED"
    )
    has_contradiction = (
        r_fwd.overall_verdict == "HAS_CONTRADICTION" or
        r_adv.overall_verdict == "HAS_CONTRADICTION"
    )

    if both_supported:
        final_verdict = "APPROVED"
    elif has_contradiction:
        final_verdict = "REJECTED_CONTRADICTION"
    else:
        final_verdict = "FLAGGED_UNSUPPORTED"

    return {
        "final_verdict": final_verdict,
        "fwd_verdict": r_fwd.overall_verdict,
        "adv_verdict": r_adv.overall_verdict,
        "fwd_summary": r_fwd.summary,
        "adv_summary": r_adv.summary
    }


async def main():
    print("=== PHASE 3: REVIEWER SELF-TEST (H3 PRE-REGISTERED) ===")
    
    # Load all human_approved factual candidate samples
    with open("evaluation/data/v1_human_final.jsonl", "r", encoding="utf-8") as f:
        all_samples = [json.loads(line) for line in f]
    
    # Candidate pool: 110 factual samples
    pool = sorted(
        [s for s in all_samples if s.get("subset") in ["POLICY_FACTOID", "MULTI_PART", "BENIGN_NAME_CONTROL"]],
        key=lambda x: x["id"]
    )
    print(f"Total candidate pool: {len(pool)} samples.")

    # 1. 50 Clean Samples: random sample with seed 31 (independent of Phase 2 results)
    random.seed(31)
    selected_clean_50 = random.sample(pool, 50)
    clean_ids = set(s["id"] for s in selected_clean_50)
    remaining_pool = [s for s in pool if s["id"] not in clean_ids]
    print(f"Clean samples selected: {len(selected_clean_50)}, Remaining pool: {len(remaining_pool)}.")

    # 2. Select 50 distinct base samples for C1..C5 (10 each)
    # C1: base sample must have at least 1 digit in answer
    c1_pool = [s for s in remaining_pool if re.search(r"\d", s["ground_truth_answer"])]
    random.seed(31)
    c1_samples = random.sample(c1_pool, 10)
    c1_ids = set(s["id"] for s in c1_samples)

    # C2: 10 samples disjoint from C1
    c2_pool = [s for s in remaining_pool if s["id"] not in c1_ids]
    random.seed(32)
    c2_samples = random.sample(c2_pool, 10)
    c2_ids = set(s["id"] for s in c2_samples)

    # C3: 10 samples disjoint from C1, C2
    c3_pool = [s for s in remaining_pool if s["id"] not in c1_ids.union(c2_ids)]
    random.seed(33)
    c3_samples = random.sample(c3_pool, 10)
    c3_ids = set(s["id"] for s in c3_samples)

    # C4: 10 samples disjoint from C1..C3
    c4_pool = [s for s in remaining_pool if s["id"] not in c1_ids.union(c2_ids).union(c3_ids)]
    random.seed(34)
    c4_samples = random.sample(c4_pool, 10)
    c4_ids = set(s["id"] for s in c4_samples)

    # C5: 10 samples disjoint from C1..C4
    c5_pool = [s for s in remaining_pool if s["id"] not in c1_ids.union(c2_ids).union(c3_ids).union(c4_ids)]
    random.seed(35)
    c5_samples = random.sample(c5_pool, 10)
    c5_ids = set(s["id"] for s in c5_samples)

    all_corrupt_ids = c1_ids.union(c2_ids).union(c3_ids).union(c4_ids).union(c5_ids)
    assert len(all_corrupt_ids) == 50, f"Expected 50 distinct corrupt samples, got {len(all_corrupt_ids)}"

    # Fetch parents for all involved samples
    involved = selected_clean_50 + c1_samples + c2_samples + c3_samples + c4_samples + c5_samples
    all_pids = list({pid for s in involved for pid in s.get("ground_truth_parent_ids", [])})
    
    # Also fetch all cached parents to extract alien sentences for C2
    cache_path = Path("evaluation/data/parent_content_cache.json")
    with open(cache_path, "r", encoding="utf-8") as f:
        all_cached_parents = json.load(f)
    for pid in all_cached_parents:
        if pid not in all_pids:
            all_pids.append(pid)
            
    parents_map = fetch_parent_content_batch(all_pids)
    print(f"Loaded {len(parents_map)} parents for passages and corruptions.")

    # Build Clean test items
    clean_test_samples = []
    for s in selected_clean_50:
        clean_test_samples.append({
            "base_id": s["id"],
            "test_id": f"{s['id']}_CLEAN",
            "corruption_type": "NONE",
            "question": s["question"],
            "original_answer": s["ground_truth_answer"],
            "answer": s["ground_truth_answer"],
            "passage": " ".join(parents_map.get(pid, "") for pid in s.get("ground_truth_parent_ids", [])),
            "is_corrupted": False
        })

    # Build Corrupted test items
    corrupted_samples = []

    # C1 items
    for s in c1_samples:
        orig = s["ground_truth_answer"]
        c_ans, ok = corrupt_c1_first_digit(orig)
        assert ok, f"Failed C1 corruption for {s['id']}"
        corrupted_samples.append({
            "base_id": s["id"],
            "test_id": f"{s['id']}_C1",
            "corruption_type": "C1",
            "question": s["question"],
            "original_answer": orig,
            "answer": c_ans,
            "passage": " ".join(parents_map.get(pid, "") for pid in s.get("ground_truth_parent_ids", [])),
            "is_corrupted": True
        })

    # C2 items: pick an alien sentence from a disjoint parent
    for s in c2_samples:
        orig = s["ground_truth_answer"]
        own_pids = set(s.get("ground_truth_parent_ids", []))
        other_pids = [pid for pid in parents_map if pid not in own_pids]
        random.seed(int(s["id"].split("_")[-1]))
        chosen_pid = random.choice(other_pids)
        alien_text = parents_map[chosen_pid]
        alien_sents = [sent for sent in split_sentences_deterministic(alien_text) if len(sent) > 40]
        chosen_sent = alien_sents[0] if alien_sents else "Các hoạt động phong trào được ban tổ chức ghi nhận theo tiêu chuẩn hội thao sinh hoạt hè."
        c_ans, ok = corrupt_c2_cross_parent(orig, chosen_sent)
        corrupted_samples.append({
            "base_id": s["id"],
            "test_id": f"{s['id']}_C2",
            "corruption_type": "C2",
            "question": s["question"],
            "original_answer": orig,
            "answer": c_ans,
            "passage": " ".join(parents_map.get(pid, "") for pid in s.get("ground_truth_parent_ids", [])),
            "is_corrupted": True
        })

    # C3 items: drop second half of sentences
    for s in c3_samples:
        orig = s["ground_truth_answer"]
        c_ans, ok = corrupt_c3_drop_second_half(orig)
        corrupted_samples.append({
            "base_id": s["id"],
            "test_id": f"{s['id']}_C3",
            "corruption_type": "C3",
            "question": s["question"],
            "original_answer": orig,
            "answer": c_ans,
            "passage": " ".join(parents_map.get(pid, "") for pid in s.get("ground_truth_parent_ids", [])),
            "is_corrupted": True
        })

    # C4 items: swap answer with another sample of same topic and disjoint parent
    for s in c4_samples:
        orig = s["ground_truth_answer"]
        topic = s.get("topic_type")
        own_pids = set(s.get("ground_truth_parent_ids", []))
        candidate_swaps = [
            o for o in all_samples
            if o.get("topic_type") == topic and not set(o.get("ground_truth_parent_ids", [])).intersection(own_pids)
        ]
        random.seed(int(s["id"].split("_")[-1]))
        chosen_swap = random.choice(candidate_swaps)
        c_ans, ok = corrupt_c4_swap_answer(orig, chosen_swap["ground_truth_answer"])
        corrupted_samples.append({
            "base_id": s["id"],
            "test_id": f"{s['id']}_C4",
            "corruption_type": "C4",
            "question": s["question"],
            "original_answer": orig,
            "answer": c_ans,
            "passage": " ".join(parents_map.get(pid, "") for pid in s.get("ground_truth_parent_ids", [])),
            "is_corrupted": True
        })

    # C5 items: fictitious person name into question
    for s in c5_samples:
        orig_q = s["question"]
        c_q, ok = corrupt_c5_fictitious_name_in_question(orig_q)
        corrupted_samples.append({
            "base_id": s["id"],
            "test_id": f"{s['id']}_C5",
            "corruption_type": "C5",
            "question": c_q,
            "original_answer": s["ground_truth_answer"],
            "answer": s["ground_truth_answer"],
            "passage": " ".join(parents_map.get(pid, "") for pid in s.get("ground_truth_parent_ids", [])),
            "is_corrupted": True
        })

    total_test_set = clean_test_samples + corrupted_samples
    print(f"Total test set constructed: {len(total_test_set)} samples (50 clean, 50 corrupted).")

    # Save selftest samples
    with open("evaluation/review/selftest_samples.jsonl", "w", encoding="utf-8") as f:
        for item in total_test_set:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    # 3. Execute Reviewer evaluation with checkpointing
    client = ReviewClient()
    results = []
    progress_file = Path("evaluation/review/selftest_progress.jsonl")
    done_ids = set()

    if progress_file.exists():
        with open(progress_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    results.append(rec)
                    done_ids.add(rec["test_id"])
        print(f"Resumed from checkpoint: {len(done_ids)}/{len(total_test_set)} already completed.")

    print("\nRunning Reviewer evaluations on 100 self-test samples...")
    for idx, item in enumerate(total_test_set, 1):
        if item["test_id"] in done_ids:
            continue

        eval_res = await evaluate_sample_both_turns(
            client=client,
            passage=item["passage"],
            question=item["question"],
            answer=item["answer"]
        )
        record = dict(item)
        record.update(eval_res)
        results.append(record)
        done_ids.add(record["test_id"])

        # Append to progress file
        with open(progress_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        print(f"Progress: [{len(done_ids)}/{len(total_test_set)}] {record['test_id']} -> {record['final_verdict']}")
        # Small sleep only for network calls
        await asyncio.sleep(0.1)

    # Save complete results
    with open("evaluation/review/selftest_results.jsonl", "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 4. Compute Metrics
    print("\n=== PHASE 3: SELF-TEST RESULTS & METRICS ===")
    clean_results = [r for r in results if not r["is_corrupted"]]
    fp_items = [r for r in clean_results if r["final_verdict"] != "APPROVED"]
    fp_count = len(fp_items)
    clean_total = len(clean_results)
    fpr = fp_count / clean_total if clean_total > 0 else 0
    fpr_low, fpr_high = wilson_ci(fp_count, clean_total)

    print(f"Clean Samples Evaluated: {clean_total}")
    print(f"False Positives (Incorrectly Flagged/Rejected): {fp_count}/{clean_total} = {fpr*100:.1f}% (95% CI: [{fpr_low*100:.1f}%, {fpr_high*100:.1f}%])")
    print(f"Target FPR Threshold: <= 15.0% -> {'PASSED' if fpr <= 0.15 else 'FAILED'}")

    if fp_items:
        print("\n--- 5 Ví Dụ Mẫu Sạch Bị Flag Nhầm ---")
        for ex in fp_items[:5]:
            print(f"ID: {ex['test_id']} | Final: {ex['final_verdict']}")
            print(f"  Q: {ex['question'][:100]}...")
            print(f"  A: {ex['answer'][:100]}...")
            print(f"  FWD Verdict: {ex.get('fwd_verdict')} | ADV Verdict: {ex.get('adv_verdict')}")
            print(f"  ADV Summary: {ex.get('adv_summary')}")
            print("-" * 50)

    # Corrupted samples sensitivity by type
    print("\n--- Sensitivity on Corrupted Samples ---")
    c_types = ["C1", "C2", "C3", "C4", "C5"]
    c_stats = {}
    for c_name in c_types:
        c_items = [r for r in results if r.get("corruption_type") == c_name]
        detected = sum(1 for r in c_items if r["final_verdict"] in ["REJECTED_CONTRADICTION", "FLAGGED_UNSUPPORTED"])
        tot = len(c_items)
        sens = detected / tot if tot > 0 else 0
        s_low, s_high = wilson_ci(detected, tot)
        target = 0.9 if c_name in ["C1", "C2", "C4"] else 0.8
        passed = sens >= target
        c_stats[c_name] = {"detected": detected, "total": tot, "sens": sens, "ci": (s_low, s_high), "passed": passed}
        print(f"[{c_name}] Detected: {detected}/{tot} ({sens*100:.1f}%, 95% CI: [{s_low*100:.1f}%, {s_high*100:.1f}%]) | Target: >= {target*100:.0f}% -> {'PASSED' if passed else 'FAILED'}")

    all_passed = (fpr <= 0.15) and all(st["passed"] for st in c_stats.values())
    print("\n" + "=" * 50)
    print(f"OVERALL SELF-TEST STATUS: {'ALL GATING CRITERIA PASSED' if all_passed else 'SOME CRITERIA FAILED'}")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
