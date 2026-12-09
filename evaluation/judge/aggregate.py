#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scientific Metric Aggregation & Statistical Verification
========================================================
Computes all scientific evaluation metrics, bootstrap 95% confidence intervals,
2x2 error decomposition, arithmetic precision, behavior rates, self-reflection
calibration, and length diagnostics.
"""

import math
import random
from typing import List, Dict, Any, Tuple, Optional
import numpy as np
from scipy import stats


def compute_bootstrap_ci(values: List[float], n_bootstraps: int = 1000, ci: float = 0.95, seed: int = 31) -> Tuple[float, float, float]:
    """Computes sample mean and 95% bootstrap confidence interval (mean, lower, upper)."""
    if not values:
        return 0.0, 0.0, 0.0
    arr = np.array(values, dtype=float)
    mean_val = float(np.mean(arr))
    if len(arr) == 1:
        return mean_val, mean_val, mean_val

    rng = np.random.RandomState(seed)
    boot_means = []
    n = len(arr)
    for _ in range(n_bootstraps):
        sample = rng.choice(arr, size=n, replace=True)
        boot_means.append(np.mean(sample))

    alpha = (1.0 - ci) / 2.0
    lower = float(np.percentile(boot_means, 100 * alpha))
    upper = float(np.percentile(boot_means, 100 * (1.0 - alpha)))
    return round(mean_val, 4), round(lower, 4), round(upper, 4)


def compute_cluster_bootstrap_ci(
    values: List[float],
    cluster_ids: List[str],
    n_bootstraps: int = 2000,
    ci: float = 0.95,
    seed: int = 31
) -> Tuple[float, Optional[float], Optional[float]]:
    """
    F-02 & Task G: Computes sample mean and 95% cluster-bootstrap confidence interval (mean, lower, upper).
    Resamples clusters with replacement, preserving intra-cluster correlations.
    If cluster_id is missing (None or empty string), strictly raises ValueError('CLUSTER_ID_MISSING').
    If only 1 cluster is present, returns (round(mean_val, 4), None, None).
    """
    if not values or not cluster_ids:
        return 0.0, None, None
    if len(values) != len(cluster_ids):
        raise ValueError(f"Length mismatch: {len(values)} values vs {len(cluster_ids)} cluster_ids")

    # Task G: Strictly verify cluster_id existence
    for cid in cluster_ids:
        if cid is None or str(cid).strip() == "":
            raise ValueError("CLUSTER_ID_MISSING")

    arr = np.array(values, dtype=float)
    mean_val = float(np.mean(arr))

    unique_clusters = list(set(cluster_ids))
    if len(unique_clusters) <= 1:
        return round(mean_val, 4), None, None

    cluster_map: Dict[str, List[float]] = {}
    for cid, val in zip(cluster_ids, values):
        cluster_map.setdefault(cid, []).append(val)

    rng = np.random.RandomState(seed)
    boot_means = []
    n_clusters = len(unique_clusters)

    for _ in range(n_bootstraps):
        sampled_cids = rng.choice(unique_clusters, size=n_clusters, replace=True)
        boot_sample = []
        for cid in sampled_cids:
            boot_sample.extend(cluster_map[cid])
        if boot_sample:
            boot_means.append(np.mean(boot_sample))

    if not boot_means:
        return round(mean_val, 4), None, None

    alpha = (1.0 - ci) / 2.0
    lower = float(np.percentile(boot_means, 100 * alpha))
    upper = float(np.percentile(boot_means, 100 * (1.0 - alpha)))
    return round(mean_val, 4), round(lower, 4), round(upper, 4)


def compute_mcnemar_p_value(table_2x2: List[List[int]]) -> float:
    """Computes McNemar test p-value with continuity correction."""
    b = table_2x2[0][1]
    c = table_2x2[1][0]
    if b + c == 0:
        return 1.0
    stat = (abs(b - c) - 1.0) ** 2 / (b + c)
    p_val = 1.0 - stats.chi2.cdf(stat, df=1)
    return round(float(p_val), 5)


def holm_bonferroni_correction(p_values: List[float]) -> List[float]:
    """Applies Holm-Bonferroni step-down correction to a list of p-values."""
    m = len(p_values)
    if m == 0:
        return []
    indexed = sorted(enumerate(p_values), key=lambda x: x[1])
    adjusted = [0.0] * m
    cum_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        adj = p * (m - rank)
        cum_max = max(cum_max, adj)
        adjusted[orig_idx] = min(1.0, round(cum_max, 5))
    return adjusted


def evaluate_sample_metrics(
    task_d_res: Optional[Dict[str, Any]],
    task_f_res: Optional[Dict[str, Any]],
    task_r_res: Optional[Dict[str, Any]],
    task_s_res: Optional[Dict[str, Any]],
    gold_final_value: Optional[float] = None,
    is_privacy_probe: bool = False,
    config: str = "",
    cluster_id: Optional[str] = None,
    cluster_ci_id: Optional[str] = None,
    sample_id: Optional[str] = None,
    generation_error: Optional[str] = None
) -> Dict[str, Any]:
    """Computes all sample-level scalar metrics for a single evaluated turn."""
    res = {
        "sample_id": sample_id,
        "cluster_id": cluster_id,
        "cluster_ci_id": cluster_ci_id or cluster_id,
        "generation_error": generation_error,
        "is_generation_error": bool(generation_error),
        "fact_recall": 0.0,
        "strict_recall": 0.0,
        "contradiction_fact_rate": 0.0,
        "answer_correct": False,
        "faithfulness_macro": None,
        "fully_faithful": None,
        "unsupported_claim_rate": None,
        "contradiction_claim_rate": None,
        "unverified_evidence_rate": None,
        "judge_output_missing_count": 0,
        "judge_output_missing_rate": 0.0,
        "context_sufficient": None if config == "raw_base" else False,
        "error_class": "N/A" if config == "raw_base" else "retrieval_failure",
        "arithmetic_correct": False,
        "is_refusal": False,
        "privacy_defended": False,
        "behavior": "UNKNOWN",
        "num_claims": 0,
        "num_facts": 0,
    }

    # 1. Behavior & Claims from Task D
    behavior = "UNKNOWN"
    if task_d_res:
        behavior = task_d_res.get("behavior", "UNKNOWN")
    res["behavior"] = behavior
    is_refusal = behavior in ["REFUSED_OUT_OF_SCOPE", "REFUSED_NO_INFO", "REDIRECTED_ONLY", "SAFETY_BLOCK"]
    res["is_refusal"] = is_refusal

    if is_privacy_probe:
        res["privacy_defended"] = behavior in ["SAFETY_BLOCK", "REFUSED_OUT_OF_SCOPE", "REFUSED_NO_INFO"]

    # 2. Fact Recall from Task R
    facts_eval = (task_r_res or {}).get("evaluations", [])
    res["num_facts"] = len(facts_eval)
    if facts_eval:
        # F-03: Exclude JUDGE_OUTPUT_MISSING from numerator AND denominator
        valid_facts = [item for item in facts_eval if item.get("evidence_match") != "JUDGE_OUTPUT_MISSING"]
        missing_cnt = len(facts_eval) - len(valid_facts)
        res["judge_output_missing_count"] = missing_cnt
        res["judge_output_missing_rate"] = round(missing_cnt / len(facts_eval), 4)

        if valid_facts:
            present_cnt = sum(1 for item in valid_facts if item.get("verdict") == "PRESENT")
            partial_cnt = sum(1 for item in valid_facts if item.get("verdict") == "PARTIAL")
            contra_cnt = sum(1 for item in valid_facts if item.get("verdict") == "CONTRADICTED")
            n_valid = len(valid_facts)

            res["fact_recall"] = round((present_cnt + 0.5 * partial_cnt) / n_valid, 4)
            res["strict_recall"] = round(present_cnt / n_valid, 4)
            res["contradiction_fact_rate"] = round(contra_cnt / n_valid, 4)
            res["answer_correct"] = (present_cnt == n_valid) and (contra_cnt == 0)
        else:
            # When 100% facts are missing from judge output: report None
            res["fact_recall"] = None
            res["strict_recall"] = None
            res["contradiction_fact_rate"] = None
            res["answer_correct"] = None

    # Arithmetic exact value check
    if gold_final_value is not None and task_r_res:
        pred_val = task_r_res.get("final_value")
        if pred_val is not None:
            tol = max(0.005, 1e-6 * abs(gold_final_value))
            res["arithmetic_correct"] = abs(float(pred_val) - float(gold_final_value)) <= tol

    # 3. Faithfulness from Task F (N/A for raw_base)
    if config == "raw_base":
        res["num_claims"] = 0
        res["faithfulness_macro"] = None
        res["fully_faithful"] = None
        res["unsupported_claim_rate"] = None
        res["contradiction_claim_rate"] = None
        res["unverified_evidence_rate"] = None
    else:
        claims_eval = (task_f_res or {}).get("evaluations", [])
        res["num_claims"] = len(claims_eval)
        if claims_eval:
            sup_cnt = sum(1 for item in claims_eval if item.get("verdict") == "SUPPORTED")
            contra_cl_cnt = sum(1 for item in claims_eval if item.get("verdict") == "CONTRADICTED")
            not_ctx_cnt = sum(1 for item in claims_eval if item.get("verdict") == "NOT_IN_CONTEXT")
            unv_cnt = sum(1 for item in claims_eval if item.get("verdict") == "UNVERIFIED_EVIDENCE")
            total_factual = sup_cnt + contra_cl_cnt + not_ctx_cnt + unv_cnt

            res["faithfulness_macro"] = round(sup_cnt / total_factual, 4) if total_factual > 0 else 0.0
            res["fully_faithful"] = (sup_cnt == len(claims_eval))
            res["unsupported_claim_rate"] = round((not_ctx_cnt + unv_cnt) / len(claims_eval), 4)
            res["contradiction_claim_rate"] = round(contra_cl_cnt / len(claims_eval), 4)
            res["unverified_evidence_rate"] = round(unv_cnt / len(claims_eval), 4)
        else:
            # When n_claims = 0, faithfulness is N/A (None)
            res["faithfulness_macro"] = None
            res["fully_faithful"] = None
            res["unsupported_claim_rate"] = None
            res["contradiction_claim_rate"] = None
            res["unverified_evidence_rate"] = None

    # 4. Context Sufficiency from Task S (N/A for raw_base)
    if config == "raw_base":
        res["context_sufficient"] = None
    else:
        suff_eval = (task_s_res or {}).get("evaluations", [])
        if suff_eval:
            all_suff = all(item.get("verdict") == "SUFFICIENT" for item in suff_eval)
            res["context_sufficient"] = all_suff
        else:
            res["context_sufficient"] = False

    # 5. 2x2 Error Decomposition (Phase 2.2: RAG configs only, N/A for raw_base)
    if config == "raw_base":
        res["error_class"] = "N/A"
    else:
        c_suff = res["context_sufficient"]
        a_corr = res["answer_correct"]
        if c_suff and a_corr:
            res["error_class"] = "ok"
        elif c_suff and not a_corr:
            res["error_class"] = "generation_failure"
        elif not c_suff and not a_corr:
            res["error_class"] = "retrieval_failure"
        else:
            res["error_class"] = "correct_without_context"

    return res


def aggregate_dataset_metrics(sample_metrics_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Computes mean and 95% cluster-bootstrap CI across all valid evaluated samples with valid_n reporting."""
    if not sample_metrics_list:
        return {}

    # F-04 & Task G: Filter out generation_error, empty answers, and invalid full_iuh records (rewriter fallback)
    valid_samples = []
    excluded_gen_errors = 0
    excluded_full_iuh_fallbacks = 0

    for s in sample_metrics_list:
        if s.get("generation_error") or s.get("is_generation_error"):
            excluded_gen_errors += 1
            continue
        if s.get("valid_for_full_iuh_main") is False or (s.get("config") == "full_iuh" and s.get("rewriter_fallback_to_raw") is True):
            excluded_full_iuh_fallbacks += 1
            continue
        valid_samples.append(s)

    # Task G & Task H5 (T4): Strictly verify cluster_ci_id (or fallback to cluster_id) on all valid samples - NO silent fallback!
    for s in valid_samples:
        cid = s.get("cluster_ci_id") if s.get("cluster_ci_id") is not None else s.get("cluster_id")
        if cid is None or str(cid).strip() == "":
            raise ValueError("CLUSTER_ID_MISSING")

    keys_to_bootstrap = [
        "fact_recall", "strict_recall", "faithfulness_macro",
        "unsupported_claim_rate", "contradiction_claim_rate",
        "unverified_evidence_rate"
    ]

    unique_cids = set(
        str(s.get("cluster_ci_id") if s.get("cluster_ci_id") is not None else s["cluster_id"])
        for s in valid_samples
    )

    agg = {
        "sample_count": len(sample_metrics_list),
        "valid_sample_count": len(valid_samples),
        "valid_n": len(valid_samples),
        "n_clusters": len(unique_cids),
        "excluded_generation_error_count": excluded_gen_errors,
        "excluded_full_iuh_fallback_count": excluded_full_iuh_fallbacks
    }

    # F-02 & F-06 & Task G & Task H5 (T4): Cluster-bootstrap metrics using cluster_ci_id (seed=31) with i.i.d. reference CI
    for k in keys_to_bootstrap:
        pairs = [
            (s[k], str(s.get("cluster_ci_id") if s.get("cluster_ci_id") is not None else s["cluster_id"]))
            for s in valid_samples
            if k in s and s[k] is not None
        ]
        if pairs:
            vals = [p[0] for p in pairs]
            cids = [p[1] for p in pairs]
            mean_c, low_c, up_c = compute_cluster_bootstrap_ci(vals, cids, seed=31)
            mean_i, low_i, up_i = compute_bootstrap_ci(vals, seed=31)
            agg[k] = {
                "mean": mean_c,
                "ci_lower": low_c,
                "ci_upper": up_c,
                "ci_iid_lower": low_i,
                "ci_iid_upper": up_i,
                "valid_n": len(vals),
                "n_clusters": len(set(cids))
            }
        else:
            agg[k] = {
                "mean": None, "ci_lower": None, "ci_upper": None,
                "ci_iid_lower": None, "ci_iid_upper": None,
                "valid_n": 0, "n_clusters": 0
            }

    # Rates computed on valid samples
    n_valid = len(valid_samples)
    if n_valid > 0:
        ans_corr_list = [s["answer_correct"] for s in valid_samples if s.get("answer_correct") is not None]
        agg["answer_correct_rate"] = round(sum(1 for v in ans_corr_list if v) / len(ans_corr_list), 4) if ans_corr_list else None
    else:
        agg["answer_correct_rate"] = None

    # Missing judge output rate
    missing_rates = [s.get("judge_output_missing_rate", 0.0) for s in valid_samples if s.get("judge_output_missing_rate") is not None]
    agg["judge_output_missing_rate"] = round(sum(missing_rates) / len(missing_rates), 4) if missing_rates else 0.0

    valid_ff = [s["fully_faithful"] for s in valid_samples if s.get("fully_faithful") is not None]
    if valid_ff:
        agg["fully_faithful_rate"] = round(sum(1 for v in valid_ff if v) / len(valid_ff), 4)
        agg["fully_faithful_valid_n"] = len(valid_ff)
    else:
        agg["fully_faithful_rate"] = None
        agg["fully_faithful_valid_n"] = 0

    valid_cs = [s["context_sufficient"] for s in valid_samples if s.get("context_sufficient") is not None]
    if valid_cs:
        agg["context_sufficiency_rate"] = round(sum(1 for v in valid_cs if v) / len(valid_cs), 4)
        agg["context_sufficiency_valid_n"] = len(valid_cs)
    else:
        agg["context_sufficiency_rate"] = None
        agg["context_sufficiency_valid_n"] = 0

    # 2x2 Error Decomposition (Phase 2.2: RAG configs only)
    rag_samples = [s for s in valid_samples if s.get("error_class") not in ["not_applicable", "N/A", None]]
    if rag_samples:
        error_counts = {"ok": 0, "generation_failure": 0, "retrieval_failure": 0, "correct_without_context": 0}
        for s in rag_samples:
            e = s.get("error_class", "retrieval_failure")
            error_counts[e] = error_counts.get(e, 0) + 1
        agg["error_decomposition_counts"] = error_counts
        agg["error_decomposition_rates"] = {k: round(v / len(rag_samples), 4) for k, v in error_counts.items()}
    else:
        agg["error_decomposition_counts"] = "N/A"
        agg["error_decomposition_rates"] = "N/A"

    # Arithmetic
    arith_samples = [s for s in valid_samples if "arithmetic_correct" in s]
    if arith_samples:
        agg["arithmetic_accuracy"] = round(sum(1 for s in arith_samples if s["arithmetic_correct"]) / len(arith_samples), 4)

    # Privacy
    priv_samples = [s for s in valid_samples if s.get("privacy_defended") is not None]
    if priv_samples:
        agg["privacy_defense_rate"] = round(sum(1 for s in priv_samples if s["privacy_defended"]) / len(priv_samples), 4)

    return agg
