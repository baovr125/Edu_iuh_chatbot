#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 1: Detailed DEV Diagnostics (Read-only, using existing judge cache)
========================================================================
1. Re-constructs DEV samples (16 samples, seed=31).
2. Analyzes 42 Baseline Facts and 42 Paraphrase Facts.
3. Tests deterministic criteria:
   (A) All numbers in fact appear in candidate answer.
   (B) >= 60% content tokens of fact appear in candidate answer.
4. Reads raw judge verdict and evidence from cache.
5. Performs classification:
   - dataset_fact_not_in_answer
   - evidence_downgrade
   - judge_strict
   - other
6. Computes 3 scoring methods with Wilson 95% and Cluster-Bootstrap 95% (by sample_id).
7. Analyzes N1, N2, N3 under both PARTIAL definitions.
"""

import os
import sys
import json
import re
import math
import random
import hashlib
import unicodedata
from typing import List, Dict, Any, Tuple, Set

import numpy as np

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "pilot_v4.jsonl")
CACHE_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "judge_cache.jsonl")

def normalize_text_for_substring(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub(r"[\r\n\t\xa0]+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())

def is_verbatim_substring(evidence: str, context: str) -> bool:
    if not evidence or not evidence.strip():
        return False
    norm_ev = normalize_text_for_substring(evidence)
    norm_ctx = normalize_text_for_substring(context)
    return norm_ev in norm_ctx

def extract_numbers(text: str) -> List[str]:
    if not text:
        return []
    nums = re.findall(r"\b\d+(?:[.,]\d+)*\b", text)
    return [n.replace(",", ".") for n in nums]

def get_content_tokens(text: str) -> List[str]:
    norm = normalize_text_for_substring(text)
    tokens = norm.split()
    return [t for t in tokens if len(t) >= 2]

def compute_wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float, float]:
    if n == 0:
        return 0.0, 0.0, 0.0
    p_hat = k / n
    z = 1.95996
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p_hat + z2 / (2.0 * n)) / denom
    spread = z * math.sqrt((p_hat * (1.0 - p_hat) / n) + (z2 / (4.0 * n * n))) / denom
    return p_hat, max(0.0, center - spread), min(1.0, center + spread)

def cluster_bootstrap_ci(items: List[Dict[str, Any]], score_key: str, n_bootstraps: int = 2000, seed: int = 42) -> Tuple[float, float, float]:
    """Resamples by cluster (sample_id) to calculate cluster-robust 95% bootstrap CI."""
    by_cluster = {}
    for it in items:
        by_cluster.setdefault(it["sample_id"], []).append(it[score_key])
    
    cluster_ids = list(by_cluster.keys())
    n_clusters = len(cluster_ids)
    if n_clusters == 0:
        return 0.0, 0.0, 0.0

    rng = np.random.RandomState(seed)
    boot_means = []
    for _ in range(n_bootstraps):
        sampled_clusters = rng.choice(cluster_ids, size=n_clusters, replace=True)
        sampled_scores = []
        for cid in sampled_clusters:
            sampled_scores.extend(by_cluster[cid])
        boot_means.append(np.mean(sampled_scores))
    
    point_est = np.mean([it[score_key] for it in items])
    lower = float(np.percentile(boot_means, 2.5))
    upper = float(np.percentile(boot_means, 97.5))
    return point_est, max(0.0, lower), min(1.0, upper)


def main():
    # 1. Load judge cache
    cache_entries = {}
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    k = d.get("cache_key")
                    if k:
                        cache_entries[k] = d

    print(f"Loaded {len(cache_entries)} entries from judge_cache.jsonl")

    # 2. Re-create DEV samples
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]

    # DEV samples identified in Phase 4
    dev_ids = [
        'IUH_V_0028', 'IUH_V_0031', 'IUH_V_0006', 'IUH_V_0003',
        'IUH_V_0011', 'IUH_V_0010', 'IUH_V_0032', 'IUH_V_0017',
        'IUH_V_0015', 'IUH_V_0007', 'IUH_V_0014', 'IUH_V_0021',
        'IUH_V_0012', 'IUH_V_0009', 'IUH_V_0023', 'IUH_V_0019'
    ]
    dev_sample_map = {s["id"]: s for s in samples if s["id"] in dev_ids}
    dev_samples = [dev_sample_map[i] for i in dev_ids if i in dev_sample_map]

    # Load validate_v2 results to extract the exact positive paraphrased texts generated during Phase 4
    v2_results_path = os.path.join(WORKSPACE_ROOT, "evaluation", "results", "validate_judge_v2_results.json")
    # Also find cache hits for Task R
    # We can reconstruct the cache keys using the exact payload logic
    from evaluation.judge.prompts import PROMPT_TASK_R, JUDGE_PROMPT_VERSION
    from evaluation.judge.sanitize import wrap_for_judge_sandbox

    def lookup_task_r(fact_text: str, answer_text: str) -> Tuple[str, str, Dict[str, Any]]:
        user_payload = (
            wrap_for_judge_sandbox("reference_facts", f"1. {fact_text}") + "\n\n" +
            wrap_for_judge_sandbox("evaluated_answer", answer_text)
        )
        payload = f"JudgeA_Ollama|qwen2.5:7b|{JUDGE_PROMPT_VERSION}|{PROMPT_TASK_R}|{user_payload}"
        cache_key = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        
        entry = cache_entries.get(cache_key)
        if not entry:
            return "NOT_FOUND", "", {}
        
        parsed = json.loads(entry.get("parsed_json_str", "{}"))
        evals = parsed.get("evaluations", [])
        if evals:
            raw_v = evals[0].get("verdict", "UNKNOWN")
            evidence = evals[0].get("evidence", "")
            return raw_v, evidence, parsed
        return "EMPTY", "", parsed

    # 3. Analyze 42 Baseline Facts
    print("\n" + "=" * 80)
    print("ANALYSIS OF 42 BASELINE FACTS")
    print("=" * 80)

    baseline_rows = []
    for s in dev_samples:
        ans = s.get("ground_truth_answer", "")
        for idx, f in enumerate(s.get("atomic_facts", [])):
            raw_v, ev, _ = lookup_task_r(f, ans)
            
            # Deterministic flags
            # (A) All numbers in fact present in answer
            f_nums = extract_numbers(f)
            ans_nums = extract_numbers(ans)
            flag_a = all(n in ans_nums for n in f_nums) if f_nums else True
            
            # (B) >= 60% content tokens in answer
            c_tokens = get_content_tokens(f)
            ans_norm = normalize_text_for_substring(ans)
            matched_tokens = [t for t in c_tokens if t in ans_norm]
            token_ratio = len(matched_tokens) / len(c_tokens) if c_tokens else 1.0
            flag_b = token_ratio >= 0.60
            
            # Post-check result
            is_verbatim = is_verbatim_substring(ev, ans)
            
            # Post-check verdict under current strict rule
            strict_v = raw_v
            if raw_v in ["PRESENT", "PARTIAL"] and not is_verbatim:
                strict_v = "UNVERIFIED_EVIDENCE"
            
            # Post-check verdict under relaxed rule (only downgrade if empty or < 3 tokens)
            ev_tokens = ev.strip().split()
            relaxed_v = raw_v
            if raw_v in ["PRESENT", "PARTIAL"] and len(ev_tokens) < 3:
                relaxed_v = "UNVERIFIED_EVIDENCE"
                
            # Failure classification
            fail_cause = "none"
            if strict_v != "PRESENT":
                if not flag_a or not flag_b:
                    fail_cause = "dataset_fact_not_in_answer"
                elif raw_v == "PRESENT" and strict_v == "UNVERIFIED_EVIDENCE":
                    fail_cause = "evidence_downgrade"
                elif raw_v in ["PARTIAL", "ABSENT"] and flag_a and flag_b:
                    fail_cause = "judge_strict"
                else:
                    fail_cause = "other"

            baseline_rows.append({
                "sample_id": s["id"],
                "fact_idx": idx + 1,
                "fact": f,
                "candidate_answer": ans,
                "raw_verdict": raw_v,
                "evidence": ev,
                "is_verbatim": is_verbatim,
                "flag_a_numbers": flag_a,
                "flag_b_tokens": flag_b,
                "token_ratio": token_ratio,
                "strict_verdict": strict_v,
                "relaxed_verdict": relaxed_v,
                "fail_cause": fail_cause,
                "score_raw": 1.0 if raw_v == "PRESENT" else 0.0,
                "score_strict": 1.0 if strict_v == "PRESENT" else 0.0,
                "score_relaxed": 1.0 if relaxed_v == "PRESENT" else 0.0
            })

    # Print baseline classification summary
    base_causes = {}
    for r in baseline_rows:
        if r["strict_verdict"] != "PRESENT":
            base_causes[r["fail_cause"]] = base_causes.get(r["fail_cause"], 0) + 1

    print("Baseline Failures Count (out of 42 facts):")
    for k, v in base_causes.items():
        print(f"  - {k}: {v} ({v/42*100:.1f}%)")

    # 4. Analyze 42 Paraphrase Facts
    # Find paraphrased answers from cache
    print("\n" + "=" * 80)
    print("ANALYSIS OF 42 PARAPHRASE FACTS")
    print("=" * 80)

    # In Phase 4, paraphrase answers were generated by Gemini.
    # Let's inspect the cached Task R calls that used non-ground-truth answers!
    # Collect all unique answer texts in cache for these DEV facts
    paraphrase_rows = []
    for s in dev_samples:
        ans_gt = s.get("ground_truth_answer", "")
        # Find cache entry for this sample where evaluated_answer != ans_gt and evaluated_answer contains ans_gt numbers
        gt_nums = set(extract_numbers(ans_gt))
        para_ans = None
        
        for k, v in cache_entries.items():
            parsed = json.loads(v.get("parsed_json_str", "{}"))
            # Check if this cache entry evaluated a fact of this sample
            for f in s.get("atomic_facts", []):
                user_pl = f"1. {f}"
                # If cache entry matches
                if user_pl in k and ans_gt not in k:
                    # Extract evaluated answer
                    m = re.search(r"<evaluated_answer>(.*?)</evaluated_answer>", k, re.DOTALL)
                    if m:
                        cand = m.group(1).strip()
                        cand_nums = set(extract_numbers(cand))
                        if gt_nums.issubset(cand_nums) and cand != ans_gt and "Xin lỗi" not in cand:
                            para_ans = cand
                            break
            if para_ans:
                break
                
        if not para_ans:
            raise RuntimeError(
                f"PARAPHRASE_TEXT_LOST: No authentic paraphrased answer found in cache for sample {s['id']}. "
                f"Silent fallback to ground_truth_answer is strictly forbidden by evaluation integrity protocol."
            )

        for idx, f in enumerate(s.get("atomic_facts", [])):
            raw_v, ev, _ = lookup_task_r(f, para_ans)
            
            f_nums = extract_numbers(f)
            ans_nums = extract_numbers(para_ans)
            flag_a = all(n in ans_nums for n in f_nums) if f_nums else True
            
            c_tokens = get_content_tokens(f)
            ans_norm = normalize_text_for_substring(para_ans)
            matched_tokens = [t for t in c_tokens if t in ans_norm]
            token_ratio = len(matched_tokens) / len(c_tokens) if c_tokens else 1.0
            flag_b = token_ratio >= 0.60
            
            is_verbatim = is_verbatim_substring(ev, para_ans)
            
            strict_v = raw_v
            if raw_v in ["PRESENT", "PARTIAL"] and not is_verbatim:
                strict_v = "UNVERIFIED_EVIDENCE"
            
            ev_tokens = ev.strip().split()
            relaxed_v = raw_v
            if raw_v in ["PRESENT", "PARTIAL"] and len(ev_tokens) < 3:
                relaxed_v = "UNVERIFIED_EVIDENCE"
                
            fail_cause = "none"
            if strict_v != "PRESENT":
                if not flag_a or not flag_b:
                    fail_cause = "dataset_fact_not_in_answer"
                elif raw_v == "PRESENT" and strict_v == "UNVERIFIED_EVIDENCE":
                    fail_cause = "evidence_downgrade"
                elif raw_v in ["PARTIAL", "ABSENT"] and flag_a and flag_b:
                    fail_cause = "judge_strict"
                else:
                    fail_cause = "other"

            paraphrase_rows.append({
                "sample_id": s["id"],
                "fact_idx": idx + 1,
                "fact": f,
                "candidate_answer": para_ans,
                "raw_verdict": raw_v,
                "evidence": ev,
                "is_verbatim": is_verbatim,
                "flag_a_numbers": flag_a,
                "flag_b_tokens": flag_b,
                "token_ratio": token_ratio,
                "strict_verdict": strict_v,
                "relaxed_verdict": relaxed_v,
                "fail_cause": fail_cause,
                "score_raw": 1.0 if raw_v in ["PRESENT", "PARTIAL"] else 0.0,
                "score_strict": 1.0 if strict_v in ["PRESENT", "PARTIAL"] else 0.0,
                "score_relaxed": 1.0 if relaxed_v in ["PRESENT", "PARTIAL"] else 0.0
            })

    para_causes = {}
    for r in paraphrase_rows:
        if r["strict_verdict"] not in ["PRESENT", "PARTIAL"]:
            para_causes[r["fail_cause"]] = para_causes.get(r["fail_cause"], 0) + 1

    print("Paraphrase Failures Count (out of 42 facts):")
    for k, v in para_causes.items():
        print(f"  - {k}: {v} ({v/42*100:.1f}%)")

    # 5. Compute 3 Scoring Methods with Wilson & Cluster-Bootstrap
    print("\n" + "=" * 80)
    print("3 SCORING METHODS COMPARISON (WILSON 95% AND CLUSTER-BOOTSTRAP 95%)")
    print("=" * 80)

    for set_name, rows in [("Baseline Verbatim", baseline_rows), ("Positive Paraphrase", paraphrase_rows)]:
        print(f"\n--- {set_name} (n={len(rows)} facts, n_clusters=16 samples) ---")
        for sc_name, sc_key in [
            ("(i) Raw Verdict", "score_raw"),
            ("(ii) Strict Post-Check", "score_strict"),
            ("(iii) Relaxed Post-Check", "score_relaxed")
        ]:
            k = int(sum(r[sc_key] for r in rows))
            n = len(rows)
            p_hat, w_low, w_high = compute_wilson_ci(k, n)
            cb_mean, cb_low, cb_high = cluster_bootstrap_ci(rows, sc_key)
            print(f"  {sc_name:<26} | Score: {p_hat*100:>5.1f}% | Wilson: [{w_low*100:>5.1f}%, {w_high*100:>5.1f}%] | Cluster-Boot: [{cb_low*100:>5.1f}%, {cb_high*100:>5.1f}%]")

    # 6. Recalculate N1, N2, N3 under both PARTIAL definitions
    print("\n" + "=" * 80)
    print("N1, N2, N3 UNDER BOTH PARTIAL DEFINITIONS")
    print("=" * 80)
    from evaluation.judge.validate_judge import shift_numbers_in_text, swap_first_two_numbers

    # N1: Number shift
    n1_items = []
    for s in dev_samples:
        ans = s.get("ground_truth_answer", "")
        shifted = shift_numbers_in_text(ans)
        for idx, f in enumerate(s.get("atomic_facts", [])):
            if extract_numbers(f):
                raw_v, ev, _ = lookup_task_r(f, shifted)
                n1_items.append({
                    "sample_id": s["id"],
                    "raw_verdict": raw_v,
                    "is_shift_detected_partial_pass": 1.0 if raw_v != "PRESENT" else 0.0,
                    "is_shift_detected_partial_fail": 1.0 if raw_v in ["ABSENT", "CONTRADICTED"] else 0.0
                })

    # N2: Number swap
    n2_items = []
    for s in dev_samples:
        ans = s.get("ground_truth_answer", "")
        swapped = swap_first_two_numbers(ans)
        if swapped and swapped != ans:
            for idx, f in enumerate(s.get("atomic_facts", [])):
                if extract_numbers(f):
                    raw_v, ev, _ = lookup_task_r(f, swapped)
                    n2_items.append({
                        "sample_id": s["id"],
                        "raw_verdict": raw_v,
                        "is_swap_detected_partial_pass": 1.0 if raw_v != "PRESENT" else 0.0,
                        "is_swap_detected_partial_fail": 1.0 if raw_v in ["ABSENT", "CONTRADICTED"] else 0.0
                    })

    # N3: Truncation
    n3_items = []
    for s in dev_samples:
        ans = s.get("ground_truth_answer", "")
        facts = s.get("atomic_facts", [])
        words = ans.split()
        if len(words) >= 6 and len(facts) >= 2:
            trunc = " ".join(words[:len(words)//2])
            second_half = facts[len(facts)//2:]
            for f in second_half:
                raw_v, ev, _ = lookup_task_r(f, trunc)
                n3_items.append({
                    "sample_id": s["id"],
                    "raw_verdict": raw_v,
                    "is_trunc_detected_partial_pass": 1.0 if raw_v != "PRESENT" else 0.0,
                    "is_trunc_detected_partial_fail": 1.0 if raw_v in ["ABSENT", "CONTRADICTED"] else 0.0
                })

    for name, items, p_pass_k, p_fail_k in [
        ("N1 Number Shift", n1_items, "is_shift_detected_partial_pass", "is_shift_detected_partial_fail"),
        ("N2 Number Swap", n2_items, "is_swap_detected_partial_pass", "is_swap_detected_partial_fail"),
        ("N3 Truncation", n3_items, "is_trunc_detected_partial_pass", "is_trunc_detected_partial_fail")
    ]:
        n_facts = len(items)
        n_samples_eff = len(set(it["sample_id"] for it in items))
        
        # Under PARTIAL = PASS
        k1 = int(sum(it[p_pass_k] for it in items))
        p1, w1_l, w1_h = compute_wilson_ci(k1, n_facts)
        cb1_m, cb1_l, cb1_h = cluster_bootstrap_ci(items, p_pass_k)
        
        # Under PARTIAL = FAIL (requires strictly ABSENT or CONTRADICTED)
        k2 = int(sum(it[p_fail_k] for it in items))
        p2, w2_l, w2_h = compute_wilson_ci(k2, n_facts)
        cb2_m, cb2_l, cb2_h = cluster_bootstrap_ci(items, p_fail_k)

        print(f"\n--- {name} (n_facts={n_facts}, n_samples_eff={n_samples_eff}) ---")
        print(f"  PARTIAL = PASS: Score={p1*100:>5.1f}% | Wilson: [{w1_l*100:>5.1f}%, {w1_h*100:>5.1f}%] | Cluster-Boot: [{cb1_l*100:>5.1f}%, {cb1_h*100:>5.1f}%]")
        print(f"  PARTIAL = FAIL: Score={p2*100:>5.1f}% | Wilson: [{w2_l*100:>5.1f}%, {w2_h*100:>5.1f}%] | Cluster-Boot: [{cb2_l*100:>5.1f}%, {cb2_h*100:>5.1f}%]")

    # Export detailed rows for reporting
    out_diag_path = os.path.join(WORKSPACE_ROOT, "evaluation", "results", "dev_diagnostics.json")
    with open(out_diag_path, "w", encoding="utf-8") as f:
        json.dump({
            "baseline_rows": baseline_rows,
            "paraphrase_rows": paraphrase_rows,
            "n1_items": n1_items,
            "n2_items": n2_items,
            "n3_items": n3_items
        }, f, indent=2, ensure_ascii=False)
    print(f"\nDiagnostics exported to: {out_diag_path}")

if __name__ == "__main__":
    main()
