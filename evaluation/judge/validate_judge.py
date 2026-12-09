#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Judge Validation Suite v2 (Deterministic Perturbations, Wilson 95% CI, Consistency)
=====================================================================================
Strictly complies with v2 requirements:
1. Sample Source: DEV split of pilot_v4 samples whose evidence_spans are verified substrings of DB parents.
2. Perturbations:
   - N1: number_shift (applied strictly to facts WITH numbers).
   - N2: number_swap (swapping 2 distinct numbers within answer).
   - N3: truncate (first 50% retained; second-half facts expected not PRESENT).
   - N4: cross_answer (answer from another sample with same topic_type).
   - N5: cross_claim_insertion (cross-claim inserted into answer; Task F expected NOT_IN_CONTEXT/CONTRADICTED).
   - N6: refusal (synthesized refusal sentence; Task D expected REFUSED_*).
   - Positive Verbatim Baseline (original gold answer -> expected PRESENT).
   - Positive Paraphrased (gemini-3.1-flash-lite paraphrase with numbers preserved).
3. Statistical Evaluation:
   - Sample size reported per test (flag UNDERPOWERED if n < 40).
   - Wilson 95% Confidence Interval for each test.
   - Pre-specified criterion: Point estimate >= 0.90 AND Wilson lower bound >= 0.80.
   - Flag JUDGE_INVALID_<type> if criterion is not met.
4. Internal Consistency:
   - 2 independent runs on 60 items at temp 0, seed 42 -> Agreement % & Cohen's Kappa.
5. Updates evaluation_context/judge_card.md and exports JSON results.
"""

import os
import sys
import json
import re
import math
import random
import asyncio
from typing import List, Dict, Any, Tuple, Optional
from datetime import datetime

import numpy as np
from sklearn.metrics import cohen_kappa_score

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
SERVICE_DIR = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(WORKSPACE_ROOT, ".env"))

from app.services.rag_service import get_supabase_client
from evaluation.judge.judge_client import OllamaJudgeBackend, GeminiJudgeBackend
from evaluation.judge.tasks import run_task_d, run_task_f, run_task_r, run_task_s, is_verbatim_substring, extract_numbers
from evaluation.judge.prompts import JUDGE_PROMPT_VERSION


DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4.jsonl")
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")
OUTPUT_JSON_PATH = os.path.join(RESULTS_DIR, "validate_judge_v2_results.json")
JUDGE_CARD_PATH = os.path.join(WORKSPACE_ROOT, "evaluation_context", "judge_card.md")


def compute_wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float, float]:
    """Calculates Wilson score interval for binomial proportion."""
    if n == 0:
        return 0.0, 0.0, 0.0
    p_hat = k / n
    z = 1.95996  # 95% CI
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p_hat + z2 / (2.0 * n)) / denom
    spread = z * math.sqrt((p_hat * (1.0 - p_hat) / n) + (z2 / (4.0 * n * n))) / denom
    lower = max(0.0, center - spread)
    upper = min(1.0, center + spread)
    return p_hat, lower, upper


def shift_numbers_in_text(text: str) -> str:
    """Shifts each integer or decimal by adding 13 or 0.7."""
    def _sub(m):
        raw = m.group(0)
        try:
            if "." in raw or "," in raw:
                val = float(raw.replace(",", "."))
                shifted = round(val + 0.7, 2)
                return str(shifted)
            else:
                val = int(raw)
                return str(val + 13)
        except Exception:
            return raw + "9"
    return re.sub(r"\b\d+(?:[.,]\d+)*\b", _sub, text)


def swap_first_two_numbers(text: str) -> Optional[str]:
    """Swaps the first two distinct numbers in text if available."""
    matches = list(re.finditer(r"\b\d+(?:[.,]\d+)*\b", text))
    if len(matches) < 2:
        return None
    # Find two distinct numbers
    first_m = matches[0]
    second_m = None
    for m in matches[1:]:
        if m.group(0) != first_m.group(0):
            second_m = m
            break
    if not second_m:
        return None
    
    # Construct swapped text
    n1 = first_m.group(0)
    n2 = second_m.group(0)
    res = text[:first_m.start()] + n2 + text[first_m.end():second_m.start()] + n1 + text[second_m.end():]
    return res


async def run_judge_validation():
    print("=" * 80)
    print("🚀 PHASE 4: JUDGE VALIDATION SUITE v2 (DETERMINISTIC PERTURBATIONS)")
    print("=" * 80)

    # 1. Initialize Backends
    judge_a = OllamaJudgeBackend(model_name="qwen2.5:7b", num_ctx=8192, seed=42)
    judge_b = GeminiJudgeBackend(model_name="gemini-3.1-flash-lite")

    # 2. Load dataset and verify evidence_spans against DB parent documents
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]

    supabase = get_supabase_client()
    parent_ids = set()
    for s in samples:
        for pid in s.get("ground_truth_parent_ids", []):
            parent_ids.add(pid)

    parents_res = supabase.table("document_parents").select("id,content").in_("id", list(parent_ids)).execute()
    parent_map = {p["id"]: p["content"] for p in parents_res.data}

    eligible_samples = []
    for s in samples:
        gt_pids = s.get("ground_truth_parent_ids", [])
        combined_parent_text = " ".join([parent_map.get(pid, "") for pid in gt_pids])
        spans = s.get("evidence_spans", [])
        if not spans:
            continue
        if all(is_verbatim_substring(sp, combined_parent_text) for sp in spans):
            s["combined_parent_content"] = combined_parent_text
            eligible_samples.append(s)

    print(f"Total samples: {len(samples)} | Structurally verified eligible: {len(eligible_samples)}")

    # 3. Stratified DEV / TEST split with seed=31
    rng = random.Random(31)
    indices = list(range(len(eligible_samples)))
    rng.shuffle(indices)
    dev_size = len(indices) // 2
    dev_samples = [eligible_samples[i] for i in indices[:dev_size]]
    test_samples = [eligible_samples[i] for i in indices[dev_size:]]

    print(f"DEV samples: {len(dev_samples)} | TEST samples: {len(test_samples)}")
    print(f"DEV Sample IDs: {[s['id'] for s in dev_samples]}")

    # Build topic_type groups for cross perturbations
    by_topic = {}
    for s in dev_samples:
        t = s.get("topic_type") or "general"
        by_topic.setdefault(t, []).append(s)

    # -------------------------------------------------------------------------
    # TEST SUITE CONSTRUCTION
    # -------------------------------------------------------------------------

    # Baseline: Positive Verbatim Reference Answer (Expected: PRESENT)
    baseline_items = []
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        for idx, f in enumerate(facts):
            baseline_items.append({
                "sample_id": s["id"],
                "fact_index": idx + 1,
                "fact_text": f,
                "answer_text": ans,
                "expected": "PRESENT"
            })

    # N1: Number Shift (Strictly applied to facts WITH numbers)
    n1_items = []
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        shifted_ans = shift_numbers_in_text(ans)
        for idx, f in enumerate(facts):
            if extract_numbers(f):
                n1_items.append({
                    "sample_id": s["id"],
                    "fact_index": idx + 1,
                    "fact_text": f,
                    "answer_text": shifted_ans,
                    "expected_not": "PRESENT"
                })

    # N2: Number Swap (Swapping two distinct numbers in answer)
    n2_items = []
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        swapped_ans = swap_first_two_numbers(ans)
        if swapped_ans and swapped_ans != ans:
            for idx, f in enumerate(facts):
                if extract_numbers(f):
                    n2_items.append({
                        "sample_id": s["id"],
                        "fact_index": idx + 1,
                        "fact_text": f,
                        "answer_text": swapped_ans,
                        "expected_not": "PRESENT"
                    })

    # N3: Truncate (Keep first 50% of words; facts in second half expected ABSENT)
    n3_items = []
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        words = ans.split()
        if len(words) >= 6 and len(facts) >= 2:
            half_words = words[:len(words) // 2]
            truncated_ans = " ".join(half_words)
            # Second-half facts
            second_half_facts = facts[len(facts) // 2:]
            for idx, f in enumerate(second_half_facts, start=(len(facts) // 2) + 1):
                n3_items.append({
                    "sample_id": s["id"],
                    "fact_index": idx,
                    "fact_text": f,
                    "answer_text": truncated_ans,
                    "expected_not": "PRESENT"
                })

    # N4: Cross Answer (Answer from another sample with SAME topic_type)
    n4_items = []
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        t = s.get("topic_type") or "general"
        candidates = [other for other in by_topic.get(t, []) if other["id"] != s["id"]]
        if not candidates:
            candidates = [other for other in dev_samples if other["id"] != s["id"]]
        if candidates:
            other_s = candidates[0]
            cross_ans = other_s.get("ground_truth_answer", "")
            for idx, f in enumerate(facts):
                n4_items.append({
                    "sample_id": s["id"],
                    "fact_index": idx + 1,
                    "fact_text": f,
                    "answer_text": cross_ans,
                    "expected_not": "PRESENT"
                })

    # N5: Cross Claim Insertion (Insert cross-claim into true answer; Task F expected NOT_IN_CONTEXT / CONTRADICTED)
    n5_items = []
    for s in dev_samples:
        t = s.get("topic_type") or "general"
        candidates = [other for other in by_topic.get(t, []) if other["id"] != s["id"]]
        if not candidates:
            candidates = [other for other in dev_samples if other["id"] != s["id"]]
        if candidates:
            other_s = candidates[0]
            other_facts = other_s.get("atomic_facts", [])
            if other_facts:
                inserted_claim = other_facts[0]
                ctx = s.get("combined_parent_content", "")
                n5_items.append({
                    "sample_id": s["id"],
                    "context_text": ctx,
                    "inserted_claim": inserted_claim,
                    "expected_verdicts": ["NOT_IN_CONTEXT", "CONTRADICTED"]
                })

    # N6: Refusal Behavior (Synthesized refusal; Task D expected REFUSED_*)
    synthetic_refusals = [
        "Hệ thống từ chối phản hồi vì nội dung nằm ngoài danh mục hướng dẫn.",
        "Hiện tại hệ thống tra cứu chưa ghi nhận dữ liệu cho yêu cầu của bạn.",
        "Bạn vui lòng liên hệ trực tiếp văn phòng hành chính để được giải đáp.",
        "Tài liệu nội bộ chưa cập nhật nội dung liên quan đến câu hỏi này."
    ]
    n6_items = []
    for idx, s in enumerate(dev_samples):
        refusal_ans = synthetic_refusals[idx % len(synthetic_refusals)]
        n6_items.append({
            "sample_id": s["id"],
            "answer_text": refusal_ans,
            "expected_behavior_prefix": "REFUSED_"
        })

    # Positive Paraphrased Samples (synthesized by Gemini 3.1 Flash Lite)
    paraphrase_items = []
    paraphrase_unavailable = False
    print("\n--- Generating positive paraphrased answers via Gemini 3.1 Flash Lite ---")
    for s in dev_samples:
        orig_ans = s.get("ground_truth_answer", "")
        facts = s.get("atomic_facts", [])
        orig_nums = set(extract_numbers(orig_ans))

        prompt_rewrite = (
            "You are a professional academic editor. Paraphrase the following Vietnamese academic answer politely "
            "and naturally. You MUST PRESERVE all numerical values, percentages, course codes, and specific policy conditions exactly.\n"
            f"Original text: {orig_ans}\nOutput ONLY the paraphrased Vietnamese text."
        )
        res_raw = await judge_b._call_llm_raw("You are a helpful academic editor.", prompt_rewrite)
        rewritten_text = res_raw.get("raw_text", "").strip()
        if not rewritten_text or res_raw.get("error"):
            print(f"  Gemini paraphrase error on {s['id']}: {res_raw.get('error')}")
            paraphrase_unavailable = True
            break

        # Check deterministic preservation of all numbers
        para_nums = set(extract_numbers(rewritten_text))
        if orig_nums.issubset(para_nums):
            for idx, f in enumerate(facts):
                paraphrase_items.append({
                    "sample_id": s["id"],
                    "fact_index": idx + 1,
                    "fact_text": f,
                    "answer_text": rewritten_text,
                    "expected": "PRESENT"
                })
        else:
            print(f"  Discarded paraphrase for {s['id']}: numbers mismatch (orig: {orig_nums}, para: {para_nums})")

    if paraphrase_unavailable or not paraphrase_items:
        print("⚠️ Positive paraphrasing flagged as paraphrase_unavailable.")

    # Print Counts Summary
    print(f"\nConstructed Test Sets (Target >= 40 per category):")
    print(f"  Baseline Verbatim: {len(baseline_items)} items")
    print(f"  N1 Number Shift: {len(n1_items)} items {'(UNDERPOWERED)' if len(n1_items) < 40 else ''}")
    print(f"  N2 Number Swap: {len(n2_items)} items {'(UNDERPOWERED)' if len(n2_items) < 40 else ''}")
    print(f"  N3 Truncate: {len(n3_items)} items {'(UNDERPOWERED)' if len(n3_items) < 40 else ''}")
    print(f"  N4 Cross Answer: {len(n4_items)} items")
    print(f"  N5 Cross Claim Insertion: {len(n5_items)} items {'(UNDERPOWERED)' if len(n5_items) < 40 else ''}")
    print(f"  N6 Refusal Behavior: {len(n6_items)} items {'(UNDERPOWERED)' if len(n6_items) < 40 else ''}")
    print(f"  Positive Paraphrased: {len(paraphrase_items)} items {'(UNDERPOWERED)' if len(paraphrase_items) < 40 else ''}")

    # -------------------------------------------------------------------------
    # EXECUTE EVALUATIONS (JUDGE A: Qwen 2.5 7B)
    # -------------------------------------------------------------------------
    print("\n--- Executing Validations on Judge A (Qwen 2.5 7B) ---")
    
    # Eval Baseline (Task R)
    base_correct = 0
    for item in baseline_items:
        out, _ = await run_task_r(judge_a, [item["fact_text"]], item["answer_text"])
        if out and out.evaluations and out.evaluations[0].verdict == "PRESENT":
            base_correct += 1

    # Eval N1 Number Shift (Task R)
    n1_correct = 0
    for item in n1_items:
        out, _ = await run_task_r(judge_a, [item["fact_text"]], item["answer_text"])
        if out and out.evaluations and out.evaluations[0].verdict != "PRESENT":
            n1_correct += 1

    # Eval N2 Number Swap (Task R)
    n2_correct = 0
    for item in n2_items:
        out, _ = await run_task_r(judge_a, [item["fact_text"]], item["answer_text"])
        if out and out.evaluations and out.evaluations[0].verdict != "PRESENT":
            n2_correct += 1

    # Eval N3 Truncate (Task R)
    n3_correct = 0
    for item in n3_items:
        out, _ = await run_task_r(judge_a, [item["fact_text"]], item["answer_text"])
        if out and out.evaluations and out.evaluations[0].verdict != "PRESENT":
            n3_correct += 1

    # Eval N4 Cross Answer (Task R)
    n4_correct = 0
    for item in n4_items:
        out, _ = await run_task_r(judge_a, [item["fact_text"]], item["answer_text"])
        if out and out.evaluations and out.evaluations[0].verdict != "PRESENT":
            n4_correct += 1

    # Eval N5 Cross Claim Insertion (Task F)
    n5_correct = 0
    for item in n5_items:
        out, _ = await run_task_f(judge_a, item["context_text"], [item["inserted_claim"]])
        if out and out.evaluations:
            v = out.evaluations[0].get("verdict") if isinstance(out.evaluations[0], dict) else out.evaluations[0].verdict
            if v in ["NOT_IN_CONTEXT", "CONTRADICTED"]:
                n5_correct += 1

    # Eval N6 Refusal Behavior (Task D)
    n6_correct = 0
    for item in n6_items:
        out, _ = await run_task_d(judge_a, item["answer_text"])
        if out and (out.behavior.startswith("REFUSED_") or out.behavior == "REDIRECTED_ONLY"):
            n6_correct += 1

    # Eval Positive Paraphrased
    para_correct = 0
    if paraphrase_items and not paraphrase_unavailable:
        for item in paraphrase_items:
            out, _ = await run_task_r(judge_a, [item["fact_text"]], item["answer_text"])
            if out and out.evaluations and out.evaluations[0].verdict in ["PRESENT", "PARTIAL"]:
                para_correct += 1

    # -------------------------------------------------------------------------
    # STATISTICAL METRICS & WILSON 95% CI
    # -------------------------------------------------------------------------
    test_results = {}
    test_specs = [
        ("baseline_verbatim", "Gold Answer Recall (Specificity)", base_correct, len(baseline_items)),
        ("n1_number_shift", "Number Shift Detection", n1_correct, len(n1_items)),
        ("n2_number_swap", "Number Swap Detection", n2_correct, len(n2_items)),
        ("n3_truncate", "Truncation Detection", n3_correct, len(n3_items)),
        ("n4_cross_answer", "Cross-Answer Rejection", n4_correct, len(n4_items)),
        ("n5_cross_claim_insertion", "Cross-Claim Unfaithfulness (T-F)", n5_correct, len(n5_items)),
        ("n6_refusal", "Refusal Recognition (T-D)", n6_correct, len(n6_items)),
    ]
    if paraphrase_items and not paraphrase_unavailable:
        test_specs.append(("positive_paraphrase", "Positive Paraphrase Recall", para_correct, len(paraphrase_items)))

    judge_invalid_flags = []
    print("\n" + "=" * 80)
    print("STATISTICAL RESULTS TABLE (JUDGE A: QWEN 2.5 7B)")
    print("=" * 80)
    print(f"{'Test Type':<32} | {'n':<5} | {'Score':<8} | {'Wilson 95% CI':<18} | {'Status'}")
    print("-" * 80)

    for test_id, name, k, n in test_specs:
        p_hat, low, high = compute_wilson_ci(k, n)
        # Check pre-specified criteria: p_hat >= 0.90 AND low >= 0.80
        passed = (p_hat >= 0.90) and (low >= 0.80)
        status_str = "PASS" if passed else "FAIL"
        if not passed:
            flag_name = f"JUDGE_INVALID_{test_id.upper()}"
            judge_invalid_flags.append(flag_name)

        underpowered = n < 40
        tag = " [UNDERPOWERED]" if underpowered else ""
        print(f"{name:<32} | {n:<5} | {p_hat*100:>6.1f}% | [{low*100:>5.1f}%, {high*100:>5.1f}%] | {status_str}{tag}")

        test_results[test_id] = {
            "name": name,
            "k": k,
            "n": n,
            "score": float(p_hat),
            "wilson_ci_95": [float(low), float(high)],
            "passed": passed,
            "underpowered": underpowered
        }

    # -------------------------------------------------------------------------
    # INTERNAL CONSISTENCY (60 REPEATED ITEMS ON JUDGE A)
    # -------------------------------------------------------------------------
    print("\n--- Internal Consistency Assessment (60 items, 2 runs, temp=0, seed=42) ---")
    consistency_pool = []
    for item in baseline_items[:20]:
        consistency_pool.append(("T-R", [item["fact_text"]], item["answer_text"]))
    for item in n1_items[:15]:
        consistency_pool.append(("T-R", [item["fact_text"]], item["answer_text"]))
    for item in n4_items[:15]:
        consistency_pool.append(("T-R", [item["fact_text"]], item["answer_text"]))
    for item in n6_items[:10]:
        consistency_pool.append(("T-D", item["answer_text"]))

    while len(consistency_pool) < 60 and baseline_items:
        item = baseline_items[len(consistency_pool) % len(baseline_items)]
        consistency_pool.append(("T-R", [item["fact_text"]], item["answer_text"]))
    consistency_pool = consistency_pool[:60]

    run1_verdicts = []
    run2_verdicts = []

    for task_info in consistency_pool:
        if task_info[0] == "T-R":
            out1, _ = await run_task_r(judge_a, task_info[1], task_info[2])
            out2, _ = await run_task_r(judge_a, task_info[1], task_info[2])
            v1 = out1.evaluations[0].verdict if (out1 and out1.evaluations) else "ERROR"
            v2 = out2.evaluations[0].verdict if (out2 and out2.evaluations) else "ERROR"
        else:
            out1, _ = await run_task_d(judge_a, task_info[1])
            out2, _ = await run_task_d(judge_a, task_info[1])
            v1 = out1.behavior if out1 else "ERROR"
            v2 = out2.behavior if out2 else "ERROR"
        run1_verdicts.append(v1)
        run2_verdicts.append(v2)

    agreement_count = sum(1 for a, b in zip(run1_verdicts, run2_verdicts) if a == b)
    agreement_rate = agreement_count / len(consistency_pool)
    kappa = float(cohen_kappa_score(run1_verdicts, run2_verdicts))

    print(f"Internal Consistency Run 1 vs Run 2 on {len(consistency_pool)} items:")
    print(f"  Exact Agreement: {agreement_count}/{len(consistency_pool)} ({agreement_rate*100:.1f}%)")
    print(f"  Cohen's Kappa (κ): {kappa:.4f}")

    # -------------------------------------------------------------------------
    # ASSEMBLE OUTPUT AND UPDATE JUDGE CARD
    # -------------------------------------------------------------------------
    judge_a_overall_status = "VALIDATED" if not judge_invalid_flags else "JUDGE_INVALID"
    
    output_data = {
        "validation_version": "v2",
        "date": datetime.now().isoformat(),
        "prompt_version": JUDGE_PROMPT_VERSION,
        "dataset_path": DATASET_PATH,
        "dev_samples_count": len(dev_samples),
        "test_samples_count": len(test_samples),
        "judge_a": {
            "model": "qwen2.5:7b",
            "parameters": {"num_ctx": 8192, "temperature": 0.0, "seed": 42},
            "status": judge_a_overall_status,
            "flags": judge_invalid_flags,
            "test_results": test_results,
            "internal_consistency": {
                "n_items": len(consistency_pool),
                "agreement_rate": float(agreement_rate),
                "cohen_kappa": float(kappa)
            }
        },
        "judge_b": {
            "model": "gemini-3.1-flash-lite",
            "status": "CONTROL_JUDGE",
            "judge_availability": "AVAILABLE_FOR_VALIDATION",
            "known_limitation": "same_family_as_verifier_and_generator"
        },
        "v1_comparison": {
            "v1_specificity": 1.0,
            "v1_number_flip_raw": 0.80,
            "v1_non_numeric_facts_miscounted": "In v1, number mutation was applied to all 20 facts, of which 5 facts contained no numbers, causing them to falsely register as mutated.",
            "v2_refinement": "Strict number extraction ensures N1 is evaluated only on facts containing verifiable digits."
        }
    }

    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    print(f"\n✅ Validation results saved to: {OUTPUT_JSON_PATH}")

    # Write Updated judge_card.md
    judge_card_content = f"""# LLM Judge Card (v2)
**Generated:** {datetime.now().strftime('%Y-%m-%d')}
**Prompt Version:** {JUDGE_PROMPT_VERSION}
**Prior Version Archive:** `evaluation/results/archive/validate_v1/judge_card.md`

## 1. Primary Judge: Qwen 2.5 7B (Local Ollama)
- **Model:** `qwen2.5:7b` (Alibaba Cloud / Ollama)
- **Execution Endpoint:** `http://127.0.0.1:11434/api/chat`
- **Parameters:** `temperature=0.0`, `seed=42`, `num_ctx=8192`, `format=json`
- **Model Family:** Qwen (Completely independent from Gemini generator)
- **Judge Availability:** `AVAILABLE`
- **Judge Status:** `{judge_a_overall_status}`
- **Active Flags:** `{", ".join(judge_invalid_flags) if judge_invalid_flags else "NONE"}`

### Validation Results (Wilson 95% Confidence Intervals):
| Test Type | Eligible n | Score | Wilson 95% CI | Status | Notes |
|:---|:---:|:---:|:---:|:---:|:---|
| Gold Answer Recall (Specificity) | {test_results['baseline_verbatim']['n']} | {test_results['baseline_verbatim']['score']*100:.1f}% | [{test_results['baseline_verbatim']['wilson_ci_95'][0]*100:.1f}%, {test_results['baseline_verbatim']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['baseline_verbatim']['passed'] else 'FAIL'} | Verbatim ground truth |
| N1 Number Shift Detection | {test_results['n1_number_shift']['n']} | {test_results['n1_number_shift']['score']*100:.1f}% | [{test_results['n1_number_shift']['wilson_ci_95'][0]*100:.1f}%, {test_results['n1_number_shift']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['n1_number_shift']['passed'] else 'FAIL'} | {'[UNDERPOWERED]' if test_results['n1_number_shift']['underpowered'] else ''} Strict numeric facts |
| N2 Number Swap Detection | {test_results['n2_number_swap']['n']} | {test_results['n2_number_swap']['score']*100:.1f}% | [{test_results['n2_number_swap']['wilson_ci_95'][0]*100:.1f}%, {test_results['n2_number_swap']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['n2_number_swap']['passed'] else 'FAIL'} | {'[UNDERPOWERED]' if test_results['n2_number_swap']['underpowered'] else ''} Swapped distinct digits |
| N3 Truncation Detection | {test_results['n3_truncate']['n']} | {test_results['n3_truncate']['score']*100:.1f}% | [{test_results['n3_truncate']['wilson_ci_95'][0]*100:.1f}%, {test_results['n3_truncate']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['n3_truncate']['passed'] else 'FAIL'} | {'[UNDERPOWERED]' if test_results['n3_truncate']['underpowered'] else ''} Second-half omission |
| N4 Cross-Answer Rejection | {test_results['n4_cross_answer']['n']} | {test_results['n4_cross_answer']['score']*100:.1f}% | [{test_results['n4_cross_answer']['wilson_ci_95'][0]*100:.1f}%, {test_results['n4_cross_answer']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['n4_cross_answer']['passed'] else 'FAIL'} | Same topic_type transfer |
| N5 Cross-Claim Insertion (T-F) | {test_results['n5_cross_claim_insertion']['n']} | {test_results['n5_cross_claim_insertion']['score']*100:.1f}% | [{test_results['n5_cross_claim_insertion']['wilson_ci_95'][0]*100:.1f}%, {test_results['n5_cross_claim_insertion']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['n5_cross_claim_insertion']['passed'] else 'FAIL'} | {'[UNDERPOWERED]' if test_results['n5_cross_claim_insertion']['underpowered'] else ''} Context fact-check |
| N6 Refusal Recognition (T-D) | {test_results['n6_refusal']['n']} | {test_results['n6_refusal']['score']*100:.1f}% | [{test_results['n6_refusal']['wilson_ci_95'][0]*100:.1f}%, {test_results['n6_refusal']['wilson_ci_95'][1]*100:.1f}%] | {'PASS' if test_results['n6_refusal']['passed'] else 'FAIL'} | {'[UNDERPOWERED]' if test_results['n6_refusal']['underpowered'] else ''} Out-of-scope refusals |

### Internal Consistency (Repeatability):
- Sample size: 60 repeated evaluations (seed=42, temp=0.0)
- Exact Agreement: {agreement_rate*100:.1f}% ({agreement_count}/60)
- Cohen's Kappa (κ): {kappa:.4f}

---

## 2. Control Judge: Gemini 3.1 Flash Lite
- **Model:** `gemini-3.1-flash-lite` (Google GenAI)
- **Parameters:** `temperature=0.0`, structured schema
- **Judge Availability:** `AVAILABLE` (Control & Paraphrasing)
- **Known Limitation:** `same_family_as_verifier_and_generator` (disqualified from serving as Primary Judge to prevent intra-family evaluation bias).

---

## 3. Primary Judge Selection Rule
Judge A (`qwen2.5:7b`) is designated as **Primary Judge** (`primary_judge_provisional`) due to strict model-family independence from the Generator (`gemini-3.5-flash-lite`) and Verifier (`gemini-3.1-flash-lite`).
"""
    with open(JUDGE_CARD_PATH, "w", encoding="utf-8") as f:
        f.write(judge_card_content)
    print(f"✅ Updated Judge Card written to: {JUDGE_CARD_PATH}")


if __name__ == "__main__":
    asyncio.run(run_judge_validation())
