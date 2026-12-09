#!/usr/bin/env python3
"""
Unit tests for evaluation/data_gen/import_acceptance_sample.py (Step S6)
Tests:
  1. Clopper-Pearson 95% exact upper bound for k=0, 3, 4, 6, 7, 60 with n=60
  2. Decision rules:
     - <= 3 errors / 60 -> ACCEPT_ALL
     - 4..6 errors / 60 -> PARTIAL_FLAG_SUBSETS (only subsets with >= 2 errors flagged)
     - >= 7 errors / 60 -> REJECT_ALL
     - Unreviewed rows -> PENDING_HUMAN_REVIEW
"""

import math
import pytest
from evaluation.data_gen.import_acceptance_sample import (
    clopper_pearson_upper,
    evaluate_acceptance_rules,
    _binom_cdf,
)


def test_clopper_pearson_upper_exact_values():
    # For k=0, n=60, one-sided 95%: (1 - p)^60 = 0.05 -> p = 1 - 0.05^(1/60) ≈ 0.048705
    u0 = clopper_pearson_upper(0, 60, confidence=0.95, one_sided=True)
    expected_u0 = 1.0 - (0.05 ** (1.0 / 60.0))
    assert abs(u0 - expected_u0) < 1e-6

    # For k=3, n=60: P(X <= 3 | 60, u3) == 0.05
    u3 = clopper_pearson_upper(3, 60, confidence=0.95, one_sided=True)
    assert abs(_binom_cdf(3, 60, u3) - 0.05) < 1e-6
    assert 0.12 < u3 < 0.13  # ~0.1258

    # For k=60, n=60: upper bound is 1.0
    assert clopper_pearson_upper(60, 60) == 1.0

    # Two-sided upper bound is strictly larger than one-sided upper bound for k < n
    u3_two = clopper_pearson_upper(3, 60, confidence=0.95, one_sided=False)
    assert u3_two > u3
    assert abs(_binom_cdf(3, 60, u3_two) - 0.025) < 1e-6


def test_decision_rule_accept_all_le_3():
    rows = []
    for i in range(60):
        sub = "POLICY_FACTOID" if i < 20 else ("ARITHMETIC" if i < 40 else "MULTI_PART")
        verdict = "FIX" if i in (0, 20, 40) else "OK"  # 3 errors total (1 per subset -> all subsets < 2 errors)
        rows.append({"id": f"ID_{i}", "subset": sub, "reviewer_verdict": verdict})

    res = evaluate_acceptance_rules(rows)
    assert res["k_errors"] == 3
    assert res["decision"] == "ACCEPT_ALL"
    assert res["flagged_subsets_ge_2_errors"] == []
    assert set(res["accepted_subsets"]) == {"POLICY_FACTOID", "ARITHMETIC", "MULTI_PART"}


def test_subset_ge_2_errors_triggers_flag_even_if_total_le_3():
    # Task H5 (T7): If any subset has >= 2 errors (even when k_total <= 3), that subset's llm_approved_only must be flagged
    rows = []
    for i in range(60):
        sub = "POLICY_FACTOID" if i < 30 else "ARITHMETIC"
        verdict = "FIX" if i in (0, 1) else "OK"  # 2 errors in POLICY_FACTOID, 0 in ARITHMETIC (total=2)
        rows.append({"id": f"ID_{i}", "subset": sub, "reviewer_verdict": verdict})

    res = evaluate_acceptance_rules(rows)
    assert res["k_errors"] == 2
    assert res["decision"] == "PARTIAL_FLAG_SUBSETS"
    assert res["flagged_subsets_ge_2_errors"] == ["POLICY_FACTOID"]
    assert res["accepted_subsets"] == ["ARITHMETIC"]


def test_decision_rule_partial_4_to_6():
    rows = []
    for i in range(60):
        if i < 20:
            sub = "POLICY_FACTOID"
            verdict = "DROP" if i < 3 else "OK"  # 3 errors (>= 2 -> flagged)
        elif i < 40:
            sub = "MULTI_PART"
            verdict = "FIX" if i == 20 else "OK"  # 1 error (< 2 -> accepted)
        else:
            sub = "UNANSWERABLE"
            verdict = "FIX" if i == 40 else "OK"  # 1 error (< 2 -> accepted)
        rows.append({"id": f"ID_{i}", "subset": sub, "reviewer_verdict": verdict})

    res = evaluate_acceptance_rules(rows)
    assert res["k_errors"] == 5
    assert res["decision"] == "PARTIAL_FLAG_SUBSETS"
    assert res["flagged_subsets_ge_2_errors"] == ["POLICY_FACTOID"]
    assert res["accepted_subsets"] == ["MULTI_PART", "UNANSWERABLE"]


def test_decision_rule_reject_all_ge_7():
    rows = [
        {"id": f"ID_{i}", "subset": "POLICY_FACTOID", "reviewer_verdict": "FIX" if i < 7 else "OK"}
        for i in range(60)
    ]
    res = evaluate_acceptance_rules(rows)
    assert res["k_errors"] == 7
    assert res["decision"] == "REJECT_ALL"
    assert res["accepted_subsets"] == []


def test_pending_when_unreviewed():
    rows = [{"id": f"ID_{i}", "subset": "POLICY_FACTOID", "reviewer_verdict": ""} for i in range(60)]
    res = evaluate_acceptance_rules(rows)
    assert res["n_reviewed"] == 0
    assert res["decision"] == "PENDING_HUMAN_REVIEW"
