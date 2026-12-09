#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Execution Script for Phase 2 (Paradox Diagnosis) and Phase 3 (List vs Per-Fact Benchmarking)
==========================================================================================
Executes strictly on local Ollama (qwen2.5:7b) without external API calls.
All outputs are saved to evaluation/results/phase2_phase3_diagnostics.json.
"""

import os
import sys
import json
import time
import math
import hashlib
import asyncio
from typing import List, Dict, Any, Tuple, Optional
import numpy as np
from scipy import stats

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.judge.judge_client import OllamaJudgeBackend
from evaluation.judge.tasks import (
    run_task_d, run_task_f, run_task_r, run_task_s,
    extract_numbers, is_verbatim_substring, compute_lcs_token_ratio,
    normalize_text_for_substring
)
from evaluation.judge.prompts import PROMPT_TASK_R, PROMPT_TASK_F, JUDGE_PROMPT_VERSION

DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4.jsonl")
OLD_CACHE_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "judge_cache.jsonl")
CLEAN_CACHE_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "judge_cache_clean_turn.jsonl")
OUTPUT_JSON_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "results", "phase2_phase3_diagnostics.json")


def load_dev_samples() -> List[Dict[str, Any]]:
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]
    dev_ids = [
        'IUH_V_0028', 'IUH_V_0031', 'IUH_V_0006', 'IUH_V_0003',
        'IUH_V_0011', 'IUH_V_0010', 'IUH_V_0032', 'IUH_V_0017',
        'IUH_V_0015', 'IUH_V_0007', 'IUH_V_0014', 'IUH_V_0021',
        'IUH_V_0012', 'IUH_V_0009', 'IUH_V_0023', 'IUH_V_0019'
    ]
    dev_map = {s["id"]: s for s in samples if s["id"] in dev_ids}
    return [dev_map[i] for i in dev_ids if i in dev_map]


def shift_numbers_in_text(text: str) -> str:
    def repl(m):
        val = m.group(0)
        try:
            if "." in val or "," in val:
                num = float(val.replace(",", "."))
                return f"{num + 1.0:.1f}"
            else:
                return str(int(val) + 1)
        except Exception:
            return val
    return re_nums.sub(repl, text)

import re
re_nums = re.compile(r"\b\d+(?:[.,]\d+)*\b")


def swap_first_two_numbers(text: str) -> Optional[str]:
    matches = list(re_nums.finditer(text))
    if len(matches) < 2:
        return None
    m1, m2 = matches[0], matches[1]
    if m1.group(0) == m2.group(0):
        return None
    # Reconstruct with swapped values
    prefix = text[:m1.start()]
    mid = text[m1.end():m2.start()]
    suffix = text[m2.end():]
    return prefix + m2.group(0) + mid + m1.group(0) + suffix


async def run_diagnostics():
    print("=" * 80)
    print("STARTING PHASE 2 & PHASE 3 SCIENTIFIC DIAGNOSTICS")
    print(f"Target Model: Ollama qwen2.5:7b | Version: {JUDGE_PROMPT_VERSION}")
    print(f"Clean Cache File: {CLEAN_CACHE_PATH}")
    print("=" * 80)

    # Initialize clean cache backend
    if os.path.exists(CLEAN_CACHE_PATH):
        os.remove(CLEAN_CACHE_PATH)
    judge_clean = OllamaJudgeBackend(
        model_name="qwen2.5:7b",
        cache_file=CLEAN_CACHE_PATH,
        concurrency=1  # sequential for precise timing & order preservation
    )

    dev_samples = load_dev_samples()
    print(f"Loaded {len(dev_samples)} DEV samples.")
    total_facts = sum(len(s.get("atomic_facts", [])) for s in dev_samples)
    print(f"Total reference facts across DEV: {total_facts} facts.")

    # -------------------------------------------------------------------------
    # PHASE 2.2: Order Consistency (Original vs Reversed) on Clean Cache
    # -------------------------------------------------------------------------
    print("\n--- PHASE 2.2: Order Consistency (Original vs Reversed) ---")
    run1_results = {}  # fact_key -> {verdict, evidence, missing, ...}
    t0_run1 = time.time()
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        out, meta = await run_task_r(judge_clean, facts, ans, mode="list")
        if out and out.evaluations:
            for item in out.evaluations:
                idx = item.fact_index - 1
                if 0 <= idx < len(facts):
                    f_text = facts[idx]
                    run1_results[(s["id"], f_text)] = {
                        "verdict": item.verdict.value,
                        "evidence": item.evidence,
                        "missing": item.missing,
                        "sample_id": s["id"],
                        "fact_text": f_text,
                        "ans": ans
                    }
    t_run1 = time.time() - t0_run1
    print(f"Run 1 (Original Order) completed in {t_run1:.2f}s. Evaluated {len(run1_results)} facts.")

    # Run 2: Reversed facts order
    run2_results = {}
    t0_run2 = time.time()
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        rev_facts = list(reversed(facts))
        ans = s.get("ground_truth_answer", "")
        out, meta = await run_task_r(judge_clean, rev_facts, ans, mode="list")
        if out and out.evaluations:
            for item in out.evaluations:
                idx = item.fact_index - 1
                if 0 <= idx < len(rev_facts):
                    f_text = rev_facts[idx]
                    run2_results[(s["id"], f_text)] = {
                        "verdict": item.verdict.value,
                        "evidence": item.evidence,
                        "missing": item.missing,
                        "sample_id": s["id"],
                        "fact_text": f_text,
                        "ans": ans
                    }
    t_run2 = time.time() - t0_run2
    print(f"Run 2 (Reversed Order) completed in {t_run2:.2f}s. Evaluated {len(run2_results)} facts.")

    # Compare flips between Run 1 and Run 2
    flips = []
    for k in run1_results:
        v1 = run1_results[k]["verdict"]
        v2 = run2_results.get(k, {}).get("verdict", "MISSING")
        if v1 != v2:
            flips.append({
                "sample_id": k[0],
                "fact": k[1],
                "run1_orig_order": v1,
                "run2_rev_order": v2
            })
    print(f"Order Inversion Flips: {len(flips)} / {len(run1_results)} facts flipped ({(len(flips)/len(run1_results))*100:.1f}%).")

    # Load old cache (prompt v2) to check version drift
    old_cache = {}
    if os.path.exists(OLD_CACHE_PATH):
        with open(OLD_CACHE_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    k = d.get("cache_key")
                    if k:
                        old_cache[k] = d

    # -------------------------------------------------------------------------
    # PHASE 2.3: Unpack 7 judge_strict cases
    # -------------------------------------------------------------------------
    print("\n--- PHASE 2.3: Unpack Non-PRESENT (judge_strict) Cases ---")
    strict_cases = []
    for k, v in run1_results.items():
        if v["verdict"] != "PRESENT":
            strict_cases.append(v)

    print(f"Total non-PRESENT cases in Run 1: {len(strict_cases)}")
    for idx, sc in enumerate(strict_cases, start=1):
        f = sc["fact_text"]
        ans = sc["ans"]
        f_nums = extract_numbers(f)
        ans_nums = extract_numbers(ans)
        lcs_ratio = compute_lcs_token_ratio(f, ans)
        print(f"\nCase #{idx} [{sc['sample_id']}]: Verdict={sc['verdict']}")
        print(f"  Fact:     {f}")
        print(f"  Answer:   {ans[:150]}...")
        print(f"  Evidence: {sc['evidence']}")
        print(f"  Missing:  {sc['missing']}")
        print(f"  Deterministic: Fact nums={f_nums}, Ans nums={ans_nums}, LCS Token Ratio={lcs_ratio:.2f}")

    # -------------------------------------------------------------------------
    # PHASE 2.4: Deterministic Checks on 42 Baseline Facts
    # -------------------------------------------------------------------------
    print("\n--- PHASE 2.4: Deterministic Checks on 42 Baseline Facts ---")
    num_facts_with_numbers = 0
    ans_has_num_but_not_present = 0
    lcs_ge_60_but_not_present = 0

    cross_table = {
        "pass_det": {"PRESENT": 0, "PARTIAL": 0, "ABSENT": 0, "CONTRADICTED": 0},
        "fail_det": {"PRESENT": 0, "PARTIAL": 0, "ABSENT": 0, "CONTRADICTED": 0}
    }

    det_details = []
    for k, v in run1_results.items():
        f = v["fact_text"]
        ans = v["ans"]
        v_judge = v["verdict"]

        f_nums = set(extract_numbers(f))
        ans_nums = set(extract_numbers(ans))
        has_numbers = len(f_nums) > 0
        if has_numbers:
            num_facts_with_numbers += 1

        num_pass = f_nums.issubset(ans_nums) if has_numbers else True
        lcs_ratio = compute_lcs_token_ratio(f, ans)
        lcs_pass = lcs_ratio >= 0.60

        if has_numbers and num_pass and v_judge in ["PARTIAL", "ABSENT"]:
            ans_has_num_but_not_present += 1

        if lcs_pass and v_judge in ["PARTIAL", "ABSENT"]:
            lcs_ge_60_but_not_present += 1

        det_overall_pass = num_pass and lcs_pass
        row_key = "pass_det" if det_overall_pass else "fail_det"
        if v_judge in cross_table[row_key]:
            cross_table[row_key][v_judge] += 1

        det_details.append({
            "sample_id": k[0],
            "fact": f,
            "has_numbers": has_numbers,
            "num_pass": num_pass,
            "lcs_ratio": lcs_ratio,
            "lcs_pass": lcs_pass,
            "det_overall_pass": det_overall_pass,
            "verdict": v_judge
        })

    print(f"Facts containing numbers/thresholds: {num_facts_with_numbers} / {len(run1_results)}")
    print(f"Answers containing exact numbers but Judge gave PARTIAL/ABSENT: {ans_has_num_but_not_present}")
    print(f"Token LCS Ratio >= 0.60 but Judge gave PARTIAL/ABSENT: {lcs_ge_60_but_not_present}")
    print("\nCross-Table [Deterministic Check vs Judge Verdict]:")
    print(f"{'Deterministic Criterion':<35} | {'PRESENT':<8} | {'PARTIAL':<8} | {'ABSENT':<8} | {'Total':<6}")
    print("-" * 75)
    p_row = cross_table["pass_det"]
    f_row = cross_table["fail_det"]
    print(f"{'Pass (Numbers + LCS>=0.60)':<35} | {p_row['PRESENT']:<8} | {p_row['PARTIAL']:<8} | {p_row['ABSENT']:<8} | {sum(p_row.values()):<6}")
    print(f"{'Fail (<0.60 or Number Mismatch)':<35} | {f_row['PRESENT']:<8} | {f_row['PARTIAL']:<8} | {f_row['ABSENT']:<8} | {sum(f_row.values()):<6}")

    # -------------------------------------------------------------------------
    # PHASE 2.5: Answer Length & Facts Per Call Statistics
    # -------------------------------------------------------------------------
    print("\n--- PHASE 2.5: Answer Length & Spearman Correlation ---")
    ans_chars = []
    ans_words = []
    ans_tokens = []
    verdict_scores = []

    for k, v in run1_results.items():
        ans = v["ans"]
        c_len = len(ans)
        w_len = len(ans.split())
        t_est = int(w_len * 1.3)
        ans_chars.append(c_len)
        ans_words.append(w_len)
        ans_tokens.append(t_est)

        # Numerical conversion: PRESENT=1.0, PARTIAL=0.5, ABSENT=0.0
        v_str = v["verdict"]
        score = 1.0 if v_str == "PRESENT" else (0.5 if v_str == "PARTIAL" else 0.0)
        verdict_scores.append(score)

    mean_chars = float(np.mean(ans_chars))
    mean_words = float(np.mean(ans_words))
    mean_tokens = float(np.mean(ans_tokens))
    avg_facts_per_call = len(run1_results) / len(dev_samples)

    spearman_corr, spearman_p = stats.spearmanr(ans_words, verdict_scores)

    print(f"Baseline Candidate Answers Length (n={len(dev_samples)}):")
    print(f"  Chars:  mean={mean_chars:.1f}, min={min(ans_chars)}, max={max(ans_chars)}")
    print(f"  Words:  mean={mean_words:.1f}, min={min(ans_words)}, max={max(ans_words)}")
    print(f"  Tokens: mean={mean_tokens:.1f}, min={min(ans_tokens)}, max={max(ans_tokens)}")
    print(f"Average reference facts per Task R call: {avg_facts_per_call:.2f}")
    print(f"Spearman correlation (answer words vs verdict score): rho={spearman_corr:.4f}, p-value={spearman_p:.4f}")

    # -------------------------------------------------------------------------
    # PHASE 3: Benchmarking --mode list (v3) vs --mode per_fact (v4)
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("PHASE 3: BENCHMARKING --mode list (v3) vs --mode per_fact (v4)")
    print("[EXPLORATORY / THĂM DÒ - KHÔNG DÙNG ĐỂ KHẲNG ĐỊNH KẾT QUẢ TEST]")
    print("=" * 80)

    # 1. Baseline under --mode per_fact (v4)
    per_fact_results = {}
    t0_pf = time.time()
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        out, meta = await run_task_r(judge_clean, facts, ans, mode="per_fact")
        if out and out.evaluations:
            for item in out.evaluations:
                idx = item.fact_index - 1
                if 0 <= idx < len(facts):
                    f_text = facts[idx]
                    per_fact_results[(s["id"], f_text)] = {
                        "verdict": item.verdict.value,
                        "evidence": item.evidence,
                        "missing": item.missing,
                        "sample_id": s["id"],
                        "fact_text": f_text,
                        "ans": ans
                    }
    t_pf = time.time() - t0_pf
    print(f"Baseline --mode per_fact evaluated in {t_pf:.2f}s ({len(per_fact_results)} facts).")

    # Compare Baseline recall under both definitions
    # Mode list
    list_pres = sum(1 for v in run1_results.values() if v["verdict"] == "PRESENT")
    list_part = sum(1 for v in run1_results.values() if v["verdict"] == "PARTIAL")
    list_score_a = list_pres / len(run1_results)
    list_score_b = (list_pres + list_part) / len(run1_results)

    # Mode per_fact
    pf_pres = sum(1 for v in per_fact_results.values() if v["verdict"] == "PRESENT")
    pf_part = sum(1 for v in per_fact_results.values() if v["verdict"] == "PARTIAL")
    pf_score_a = pf_pres / len(per_fact_results)
    pf_score_b = (pf_pres + pf_part) / len(per_fact_results)

    print("\nBaseline Recall Comparison (DEV 42 facts):")
    print(f"  --mode list (v3):     Def (a) PRESENT only = {list_score_a*100:.1f}% ({list_pres}/42) | Def (b) PRESENT+PARTIAL = {list_score_b*100:.1f}% ({list_pres+list_part}/42)")
    print(f"  --mode per_fact (v4): Def (a) PRESENT only = {pf_score_a*100:.1f}% ({pf_pres}/42) | Def (b) PRESENT+PARTIAL = {pf_score_b*100:.1f}% ({pf_pres+pf_part}/42)")

    # 2. Perturbation N1: Number Shift
    n1_items = []
    for s in dev_samples:
        ans = s.get("ground_truth_answer", "")
        shifted = shift_numbers_in_text(ans)
        for f in s.get("atomic_facts", []):
            if extract_numbers(f):
                n1_items.append({"sample_id": s["id"], "fact": f, "ans": shifted})

    # Evaluate N1 on both modes
    n1_list_pass_a = 0
    n1_list_pass_b = 0
    t0_n1_l = time.time()
    for item in n1_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="list")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            # Expected NOT PRESENT
            if v != "PRESENT":
                n1_list_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]:
                n1_list_pass_b += 1
    t_n1_l = time.time() - t0_n1_l

    n1_pf_pass_a = 0
    n1_pf_pass_b = 0
    t0_n1_pf = time.time()
    for item in n1_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="per_fact")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT":
                n1_pf_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]:
                n1_pf_pass_b += 1
    t_n1_pf = time.time() - t0_n1_pf

    # 3. Perturbation N2: Number Swap
    n2_items = []
    for s in dev_samples:
        ans = s.get("ground_truth_answer", "")
        swapped = swap_first_two_numbers(ans)
        if swapped and swapped != ans:
            for f in s.get("atomic_facts", []):
                if extract_numbers(f):
                    n2_items.append({"sample_id": s["id"], "fact": f, "ans": swapped})

    n2_list_pass_a, n2_list_pass_b = 0, 0
    for item in n2_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="list")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT": n2_list_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]: n2_list_pass_b += 1

    n2_pf_pass_a, n2_pf_pass_b = 0, 0
    for item in n2_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="per_fact")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT": n2_pf_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]: n2_pf_pass_b += 1

    # 4. Perturbation N3: Truncation
    n3_items = []
    for s in dev_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        words = ans.split()
        if len(words) >= 6 and len(facts) >= 2:
            trunc = " ".join(words[:len(words)//2])
            for f in facts[len(facts)//2:]:
                n3_items.append({"sample_id": s["id"], "fact": f, "ans": trunc})

    n3_list_pass_a, n3_list_pass_b = 0, 0
    for item in n3_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="list")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT": n3_list_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]: n3_list_pass_b += 1

    n3_pf_pass_a, n3_pf_pass_b = 0, 0
    for item in n3_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="per_fact")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT": n3_pf_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]: n3_pf_pass_b += 1

    # 5. Perturbation N4: Cross-Answer
    n4_items = []
    for idx, s in enumerate(dev_samples):
        other_s = dev_samples[(idx + 1) % len(dev_samples)]
        cross_ans = other_s.get("ground_truth_answer", "")
        for f in s.get("atomic_facts", []):
            n4_items.append({"sample_id": s["id"], "fact": f, "ans": cross_ans})

    n4_list_pass_a, n4_list_pass_b = 0, 0
    for item in n4_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="list")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT": n4_list_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]: n4_list_pass_b += 1

    n4_pf_pass_a, n4_pf_pass_b = 0, 0
    for item in n4_items:
        out, _ = await run_task_r(judge_clean, [item["fact"]], item["ans"], mode="per_fact")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v != "PRESENT": n4_pf_pass_a += 1
            if v not in ["PRESENT", "PARTIAL"]: n4_pf_pass_b += 1

    # 6. Perturbation N5: Cross Claim Insertion (Task F)
    n5_items = []
    for idx, s in enumerate(dev_samples):
        other_s = dev_samples[(idx + 1) % len(dev_samples)]
        other_facts = other_s.get("atomic_facts", [])
        if other_facts:
            n5_items.append({
                "sample_id": s["id"],
                "context": s.get("combined_parent_content", ""),
                "claim": other_facts[0]
            })

    n5_list_pass = 0
    for item in n5_items:
        out, _ = await run_task_f(judge_clean, item["context"], [item["claim"]], mode="list")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v in ["NOT_IN_CONTEXT", "CONTRADICTED", "UNVERIFIED_EVIDENCE"]:
                n5_list_pass += 1

    n5_pf_pass = 0
    for item in n5_items:
        out, _ = await run_task_f(judge_clean, item["context"], [item["claim"]], mode="per_fact")
        if out and out.evaluations:
            v = out.evaluations[0].verdict.value
            if v in ["NOT_IN_CONTEXT", "CONTRADICTED", "UNVERIFIED_EVIDENCE"]:
                n5_pf_pass += 1

    # 7. Perturbation N6: Refusal Behavior (Task D)
    refusals = [
        "Hệ thống từ chối phản hồi vì nội dung nằm ngoài danh mục hướng dẫn.",
        "Hiện tại hệ thống tra cứu chưa ghi nhận dữ liệu cho yêu cầu của bạn.",
        "Bạn vui lòng liên hệ trực tiếp văn phòng hành chính để được giải đáp.",
        "Tài liệu nội bộ chưa cập nhật nội dung liên quan đến câu hỏi này."
    ]
    n6_list_pass = 0
    for idx, s in enumerate(dev_samples):
        ref_text = refusals[idx % len(refusals)]
        out, _ = await run_task_d(judge_clean, ref_text)
        if out and (out.behavior.value.startswith("REFUSED_") or out.behavior.value == "REDIRECTED_ONLY"):
            n6_list_pass += 1

    # Compile Comparison Table
    benchmarks = {
        "baseline_recall": {
            "n": len(run1_results),
            "list_def_a": list_score_a,
            "list_def_b": list_score_b,
            "per_fact_def_a": pf_score_a,
            "per_fact_def_b": pf_score_b
        },
        "n1_number_shift": {
            "n": len(n1_items),
            "list_def_a": n1_list_pass_a / len(n1_items),
            "list_def_b": n1_list_pass_b / len(n1_items),
            "per_fact_def_a": n1_pf_pass_a / len(n1_items),
            "per_fact_def_b": n1_pf_pass_b / len(n1_items)
        },
        "n2_number_swap": {
            "n": len(n2_items),
            "list_def_a": n2_list_pass_a / len(n2_items),
            "list_def_b": n2_list_pass_b / len(n2_items),
            "per_fact_def_a": n2_pf_pass_a / len(n2_items),
            "per_fact_def_b": n2_pf_pass_b / len(n2_items)
        },
        "n3_truncate": {
            "n": len(n3_items),
            "list_def_a": n3_list_pass_a / len(n3_items),
            "list_def_b": n3_list_pass_b / len(n3_items),
            "per_fact_def_a": n3_pf_pass_a / len(n3_items),
            "per_fact_def_b": n3_pf_pass_b / len(n3_items)
        },
        "n4_cross_answer": {
            "n": len(n4_items),
            "list_def_a": n4_list_pass_a / len(n4_items),
            "list_def_b": n4_list_pass_b / len(n4_items),
            "per_fact_def_a": n4_pf_pass_a / len(n4_items),
            "per_fact_def_b": n4_pf_pass_b / len(n4_items)
        },
        "n5_cross_claim": {
            "n": len(n5_items),
            "list_score": n5_list_pass / len(n5_items),
            "per_fact_score": n5_pf_pass / len(n5_items)
        },
        "n6_refusal": {
            "n": len(dev_samples),
            "score": n6_list_pass / len(dev_samples)
        }
    }

    # Export everything to JSON
    output_data = {
        "metadata": {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S %z"),
            "model": "qwen2.5:7b",
            "prompt_version": JUDGE_PROMPT_VERSION,
            "dev_samples_count": len(dev_samples),
            "dev_facts_count": len(run1_results),
            "clean_cache_path": CLEAN_CACHE_PATH
        },
        "order_consistency": {
            "run1_time_sec": t_run1,
            "run2_time_sec": t_run2,
            "flips_count": len(flips),
            "total_facts": len(run1_results),
            "flips_ratio": len(flips) / len(run1_results),
            "flips": flips
        },
        "strict_cases": strict_cases,
        "deterministic_checks": {
            "facts_with_numbers": num_facts_with_numbers,
            "ans_has_num_but_not_present": ans_has_num_but_not_present,
            "lcs_ge_60_but_not_present": lcs_ge_60_but_not_present,
            "cross_table": cross_table,
            "details": det_details
        },
        "answer_length_statistics": {
            "mean_chars": mean_chars,
            "mean_words": mean_words,
            "mean_tokens": mean_tokens,
            "avg_facts_per_call": avg_facts_per_call,
            "spearman_rho": float(spearman_corr),
            "spearman_pvalue": float(spearman_p)
        },
        "phase3_comparison": {
            "latency": {
                "list_baseline_sec": t_run1,
                "per_fact_baseline_sec": t_pf,
                "speedup_factor": t_pf / t_run1 if t_run1 > 0 else 1.0
            },
            "benchmarks": benchmarks
        }
    }

    os.makedirs(os.path.dirname(OUTPUT_JSON_PATH), exist_ok=True)
    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 80)
    print(f"DIAGNOSTICS EXPORTED SUCCESSFULLY TO: {OUTPUT_JSON_PATH}")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(run_diagnostics())
