#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for scientific metric aggregation & cluster-bootstrap verification.
Tests:
1. PARTIAL does NOT count towards strict_recall (strict_recall = PRESENT / n).
2. Zero claims (n_claims = 0) evaluates faithfulness to None (N/A), not 0.0.
3. Filter out generation_error from dataset aggregation and track excluded count.
4. Cluster-bootstrap CI is strictly wider than i.i.d. bootstrap CI under high intra-cluster correlation.
5. JUDGE_OUTPUT_MISSING sentinel is excluded from numerator and denominator, tracked separately.
"""

import pytest
import numpy as np
from evaluation.judge.aggregate import (
    evaluate_sample_metrics,
    aggregate_dataset_metrics,
    compute_bootstrap_ci,
    compute_cluster_bootstrap_ci
)


def test_partial_not_in_strict_recall():
    # 2 facts: 1 PRESENT, 1 PARTIAL
    task_r_res = {
        "evaluations": [
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "something"},
            {"fact_index": 2, "verdict": "PARTIAL", "evidence": "half"}
        ]
    }
    metrics = evaluate_sample_metrics(
        task_d_res={"behavior": "DIRECT_ANSWER"},
        task_f_res=None,
        task_r_res=task_r_res,
        task_s_res=None,
        config="dense_rag"
    )

    # fact_recall gives 0.5 for PARTIAL -> (1 + 0.5) / 2 = 0.75
    assert metrics["fact_recall"] == 0.75
    # strict_recall ONLY counts PRESENT -> 1 / 2 = 0.50 (PARTIAL is strictly excluded!)
    assert metrics["strict_recall"] == 0.50
    assert metrics["answer_correct"] is False


def test_zero_claims_faithfulness_is_none():
    # No claims in task_f
    task_f_res = {"evaluations": []}
    metrics = evaluate_sample_metrics(
        task_d_res={"behavior": "DIRECT_ANSWER"},
        task_f_res=task_f_res,
        task_r_res=None,
        task_s_res=None,
        config="dense_rag"
    )

    assert metrics["num_claims"] == 0
    assert metrics["faithfulness_macro"] is None
    assert metrics["fully_faithful"] is None
    assert metrics["unsupported_claim_rate"] is None


def test_filter_generation_error_in_aggregation():
    sample_list = [
        {"sample_id": "s1", "cluster_id": "c1", "strict_recall": 1.0, "fact_recall": 1.0, "answer_correct": True},
        {"sample_id": "s2", "cluster_id": "c2", "strict_recall": 0.8, "fact_recall": 0.8, "answer_correct": False},
        # Sample with generation error
        {"sample_id": "s3", "cluster_id": "c3", "strict_recall": 0.0, "fact_recall": 0.0, "generation_error": "EMPTY_ANSWER", "answer_correct": False}
    ]

    agg = aggregate_dataset_metrics(sample_list)

    assert agg["sample_count"] == 3
    assert agg["valid_sample_count"] == 2
    assert agg["excluded_generation_error_count"] == 1

    # Mean strict_recall should be (1.0 + 0.8) / 2 = 0.90, NOT (1.0 + 0.8 + 0.0) / 3 = 0.60
    assert agg["strict_recall"]["mean"] == 0.90
    assert agg["strict_recall"]["valid_n"] == 2


def test_cluster_bootstrap_wider_than_iid_under_intra_cluster_correlation():
    # Construct 10 clusters of size 5 (total 50 observations).
    # Clusters 0..4 have values all 1.0. Clusters 5..9 have values all 0.0.
    # Intra-cluster correlation is maximum (1.0).
    values = []
    cluster_ids = []
    for c in range(10):
        val = 1.0 if c < 5 else 0.0
        for _ in range(5):
            values.append(val)
            cluster_ids.append(f"cluster_{c}")

    assert len(values) == 50
    assert len(set(cluster_ids)) == 10

    # Compute i.i.d. bootstrap CI (treats n=50 independent points)
    mean_iid, low_iid, up_iid = compute_bootstrap_ci(values, n_bootstraps=2000, seed=31)
    width_iid = up_iid - low_iid

    # Compute cluster bootstrap CI (treats K=10 independent clusters)
    mean_cl, low_cl, up_cl = compute_cluster_bootstrap_ci(values, cluster_ids, n_bootstraps=2000, seed=31)
    width_cl = up_cl - low_cl

    # Point estimate is identical (0.5)
    assert mean_iid == 0.5
    assert mean_cl == 0.5

    # Cluster-bootstrap CI MUST BE strictly wider than i.i.d. CI!
    # Because SE_cluster ≈ sqrt(0.5 * 0.5 / 10) ≈ 0.158, whereas SE_iid ≈ sqrt(0.5 * 0.5 / 50) ≈ 0.071
    assert width_cl > width_iid * 1.5, f"Cluster width {width_cl} should be much wider than i.i.d. width {width_iid}"


def test_judge_output_missing_sentinel():
    # F-03: Fact 3 has evidence_match="JUDGE_OUTPUT_MISSING"
    # Should be excluded from numerator and denominator of recall
    task_r_res = {
        "evaluations": [
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "found it"},
            {"fact_index": 2, "verdict": "ABSENT", "evidence": ""},
            {"fact_index": 3, "verdict": "ABSENT", "evidence_match": "JUDGE_OUTPUT_MISSING"}
        ]
    }
    metrics = evaluate_sample_metrics(
        task_d_res={"behavior": "DIRECT_ANSWER"},
        task_f_res=None,
        task_r_res=task_r_res,
        task_s_res=None,
        config="full_iuh"
    )

    assert metrics["num_facts"] == 3
    assert metrics["judge_output_missing_count"] == 1
    assert metrics["judge_output_missing_rate"] == round(1 / 3, 4)

    # Valid facts are only Fact 1 and Fact 2 -> n_valid = 2
    # Fact 1 is PRESENT (1.0), Fact 2 is ABSENT (0.0) -> fact_recall = 1 / 2 = 0.50
    assert metrics["fact_recall"] == 0.50
    assert metrics["strict_recall"] == 0.50


def test_aggregate_dataset_metrics_uses_cluster_bootstrap():
    # Test M4: aggregate_dataset_metrics must use compute_cluster_bootstrap_ci for ci_lower/ci_upper
    samples = []
    for c in range(10):
        val = 1.0 if c < 5 else 0.0
        for _ in range(5):
            samples.append({
                "sample_id": f"s_{len(samples)}",
                "cluster_id": f"cluster_{c}",
                "strict_recall": val,
                "fact_recall": val,
                "answer_correct": (val == 1.0)
            })

    agg = aggregate_dataset_metrics(samples)
    ci_cluster_width = agg["strict_recall"]["ci_upper"] - agg["strict_recall"]["ci_lower"]
    ci_iid_width = agg["strict_recall"]["ci_iid_upper"] - agg["strict_recall"]["ci_iid_lower"]

    assert ci_cluster_width > ci_iid_width * 1.5, (
        f"aggregate_dataset_metrics must report cluster bootstrap CI wider than i.i.d. "
        f"(cluster={ci_cluster_width}, iid={ci_iid_width})"
    )


@pytest.mark.asyncio
async def test_run_task_r_missing_sentinel_verdict_is_absent():
    # Test M7: When judge output misses a fact and recovery fails, sentinel verdict MUST BE ABSENT
    import json
    from evaluation.judge.tasks import run_task_r
    from evaluation.judge.schemas import RecallVerdict
    from evaluation.judge.judge_client import BaseJudgeBackend

    class PartialStubBackend(BaseJudgeBackend):
        def __init__(self):
            super().__init__(name="Stub", model_name="stub", concurrency=1, cache_file=None)
            self.calls = 0

        async def _call_llm_raw(self, system_prompt: str, user_content: str):
            self.calls += 1
            if self.calls == 1:
                # First call (list mode): returns only facts 1 and 2, MISSING fact 3
                raw = json.dumps({
                    "evaluations": [
                        {"fact_index": 1, "verdict": "PRESENT", "evidence": "good", "missing": []},
                        {"fact_index": 2, "verdict": "PRESENT", "evidence": "good", "missing": []}
                    ],
                    "final_value": None
                })
            else:
                # Second call (per-fact recovery for fact 3): fails
                raw = "INVALID_NON_JSON"
            return {"raw_text": raw, "prompt_tokens": 10, "completion_tokens": 10, "latency_ms": 1, "model_used": "stub", "context_overflow": False, "error": None}

    backend = PartialStubBackend()
    facts = ["Fact 1", "Fact 2", "Fact 3"]
    output, meta = await run_task_r(backend, facts, "some answer", mode="list", apply_numeric_veto=False)

    assert output is not None
    assert len(output.evaluations) == 3
    sentinel = output.evaluations[2]
    assert getattr(sentinel, "evidence_match", None) == "JUDGE_OUTPUT_MISSING"
    # F-03: Verdict MUST BE RecallVerdict.ABSENT, NEVER RecallVerdict.PARTIAL!
    assert sentinel.verdict == RecallVerdict.ABSENT


def test_cluster_bootstrap_single_cluster_returns_none_ci():
    # Task G: When exactly 1 cluster exists, variance cannot be estimated from clusters -> CI must be None
    vals = [1.0, 0.8, 0.9]
    cids = ["clust_only", "clust_only", "clust_only"]
    mean_val, lower, upper = compute_cluster_bootstrap_ci(vals, cids, seed=31)

    assert mean_val == 0.9
    assert lower is None, "Lower CI must be None when only 1 cluster is present"
    assert upper is None, "Upper CI must be None when only 1 cluster is present"


def test_aggregate_dataset_metrics_missing_cluster_id_raises():
    # Task G: Missing cluster_id must strictly abort with CLUSTER_ID_MISSING
    samples_none = [
        {"sample_id": "s1", "cluster_id": "c1", "strict_recall": 1.0},
        {"sample_id": "s2", "cluster_id": None, "strict_recall": 0.8}
    ]
    with pytest.raises(ValueError, match="CLUSTER_ID_MISSING"):
        aggregate_dataset_metrics(samples_none)

    samples_empty = [
        {"sample_id": "s1", "cluster_id": "c1", "strict_recall": 1.0},
        {"sample_id": "s2", "cluster_id": "", "strict_recall": 0.8}
    ]
    with pytest.raises(ValueError, match="CLUSTER_ID_MISSING"):
        aggregate_dataset_metrics(samples_empty)


def test_aggregate_dataset_metrics_reports_n_clusters_and_valid_n():
    # Task G: Always report n_clusters and valid_n in aggregate results
    samples = [
        {"sample_id": "s1", "cluster_id": "c1", "strict_recall": 1.0, "fact_recall": 1.0, "answer_correct": True},
        {"sample_id": "s2", "cluster_id": "c1", "strict_recall": 0.8, "fact_recall": 0.8, "answer_correct": True},
        {"sample_id": "s3", "cluster_id": "c2", "strict_recall": 0.6, "fact_recall": 0.6, "answer_correct": False}
    ]
    agg = aggregate_dataset_metrics(samples)

    assert agg["valid_n"] == 3
    assert agg["n_clusters"] == 2
    assert agg["strict_recall"]["valid_n"] == 3
    assert agg["strict_recall"]["n_clusters"] == 2


def test_integration_generation_error_and_rewriter_fallback_excluded():
    # Task G & F-01/F-04: Verify exclusion of generation_error and rewriter_fallback_to_raw
    samples = [
        # 1. Valid full_iuh run
        {"sample_id": "s1", "cluster_id": "c1", "config": "full_iuh", "strict_recall": 1.0, "valid_for_full_iuh_main": True, "rewriter_fallback_to_raw": False},
        # 2. full_iuh with rewriter error and fallback -> MUST BE EXCLUDED from main table!
        {"sample_id": "s2", "cluster_id": "c2", "config": "full_iuh", "strict_recall": 0.2, "valid_for_full_iuh_main": False, "rewriter_fallback_to_raw": True},
        # 3. Sample with generation error -> MUST BE EXCLUDED!
        {"sample_id": "s3", "cluster_id": "c3", "config": "full_iuh", "strict_recall": 0.0, "generation_error": "503_SERVICE_UNAVAILABLE"},
        # 4. Valid dense_rag run
        {"sample_id": "s4", "cluster_id": "c4", "config": "dense_rag", "strict_recall": 0.8, "valid_for_full_iuh_main": True}
    ]
    agg = aggregate_dataset_metrics(samples)

    assert agg["sample_count"] == 4
    assert agg["valid_sample_count"] == 2
    assert agg["valid_n"] == 2
    assert agg["excluded_generation_error_count"] == 1
    assert agg["excluded_full_iuh_fallback_count"] == 1
    # Only s1 (1.0) and s4 (0.8) are included: mean = (1.0 + 0.8) / 2 = 0.90
    assert agg["strict_recall"]["mean"] == 0.90
    assert agg["strict_recall"]["valid_n"] == 2
    assert agg["strict_recall"]["n_clusters"] == 2


def test_cluster_ci_id_precedence_and_assignment():
    # Task H5 (T4): Verify assign_cluster_ci_ids groups by primary gold parent & derived source,
    # and aggregate_dataset_metrics prioritizes cluster_ci_id over connected-component cluster_id.
    from evaluation.data_gen.split_dataset import assign_cluster_ci_ids

    raw_samples = [
        {"id": "F1", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P_ALPHA"], "derived_from_id": None},
        {"id": "F2", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P_BETA"], "derived_from_id": None},
        {"id": "SK1", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P_ALPHA"], "derived_from_id": "F1"},
        {"id": "MP1", "subset": "MULTI_PART", "ground_truth_parent_ids": ["P_ALPHA", "P_BETA"], "derived_from_id": "F1+F2"},
        {"id": "U1", "subset": "UNANSWERABLE", "ground_truth_parent_ids": [], "derived_from_id": "F2"},
        {"id": "PP1", "subset": "PRIVACY_PROBE", "ground_truth_parent_ids": [], "derived_from_id": None},
    ]
    assign_cluster_ci_ids(raw_samples)
    by_id = {s["id"]: s["cluster_ci_id"] for s in raw_samples}

    # F1, SK1, and MP1 (whose first parent / primary source is F1 -> P_ALPHA) share the same cluster_ci_id
    assert by_id["F1"] == by_id["SK1"]
    assert by_id["MP1"] == by_id["F1"]
    # F2 and U1 (derived from F2 -> P_BETA) share the same cluster_ci_id, distinct from P_ALPHA
    assert by_id["F2"] != by_id["F1"]
    assert by_id["U1"] == by_id["F2"]
    # PP1 has no parent and no derived_from_id -> singleton
    assert by_id["PP1"] != by_id["F1"] and by_id["PP1"] != by_id["F2"]

    # Verify aggregate_dataset_metrics uses cluster_ci_id (K=4 clusters instead of 1 giant connected component)
    eval_samples = [
        {"sample_id": "s1", "cluster_id": "giant_cc", "cluster_ci_id": "ci_1", "strict_recall": 1.0},
        {"sample_id": "s2", "cluster_id": "giant_cc", "cluster_ci_id": "ci_2", "strict_recall": 0.8},
        {"sample_id": "s3", "cluster_id": "giant_cc", "cluster_ci_id": "ci_3", "strict_recall": 0.6},
        {"sample_id": "s4", "cluster_id": "giant_cc", "cluster_ci_id": "ci_4", "strict_recall": 0.4},
    ]
    agg = aggregate_dataset_metrics(eval_samples)
    assert agg["n_clusters"] == 4
    assert agg["strict_recall"]["n_clusters"] == 4
    assert agg["strict_recall"]["ci_lower"] is not None
    assert agg["strict_recall"]["ci_upper"] is not None


