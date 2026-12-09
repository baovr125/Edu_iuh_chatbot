#!/usr/bin/env python3
"""
Step S6: Acceptance Sample Importer & Clopper-Pearson Upper Bound Calculator
Reads a human-reviewed acceptance_sample.csv and computes:
  - Error count per subset (where reviewer_verdict in {'FIX', 'DROP'})
  - Exact Clopper-Pearson 95% upper confidence bound (function of k, n)
  - Locked decision rule:
      * <= 3 errors / 60: ACCEPT_ALL (accept entire llm_approved_only group)
      * 4 - 6 errors / 60: PARTIAL_FLAG_SUBSETS (flag needs_human_check only for subsets with >= 2 errors)
      * >= 7 errors / 60: REJECT_ALL (reject entire llm_approved_only group)
"""

import csv
import math
import argparse
from pathlib import Path
from typing import Dict, List, Any


def _binom_cdf(k: int, n: int, p: float) -> float:
    """Computes P(X <= k) for X ~ Binomial(n, p) exactly using math.comb."""
    if p <= 0.0:
        return 1.0 if k >= 0 else 0.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    total = 0.0
    for i in range(0, k + 1):
        total += math.comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i))
    return min(1.0, max(0.0, total))


def clopper_pearson_upper(k: int, n: int, confidence: float = 0.95, one_sided: bool = True) -> float:
    """
    Computes the exact Clopper-Pearson upper confidence bound for k errors in n trials.
    Solves P(X <= k | n, p_upper) = alpha_tail via bisection to 1e-12 precision.
    - If one_sided=True (default for upper bound): alpha_tail = 1.0 - confidence (0.05 for 95%).
    - If one_sided=False (two-sided interval upper bound): alpha_tail = (1.0 - confidence) / 2.0 (0.025 for 95%).
    """
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 0 or k > n:
        raise ValueError(f"k ({k}) must be between 0 and n ({n})")
    if k == n:
        return 1.0

    alpha_tail = (1.0 - confidence) if one_sided else (1.0 - confidence) / 2.0
    low, high = 0.0, 1.0
    for _ in range(60):
        mid = (low + high) / 2.0
        if _binom_cdf(k, n, mid) > alpha_tail:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def evaluate_acceptance_rules(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Evaluates acceptance sample rows according to the locked S6 decision rules:
      - <= 3 errors: ACCEPT_ALL
      - 4..6 errors: PARTIAL_FLAG_SUBSETS (flag subsets with >= 2 errors)
      - >= 7 errors: REJECT_ALL
    """
    n_total = len(rows)
    n_reviewed = 0
    k_total = 0
    subset_stats: Dict[str, Dict[str, int]] = {}

    for r in rows:
        sub = (r.get("subset") or "UNKNOWN").strip()
        verdict = (r.get("reviewer_verdict") or "").strip().upper()
        if sub not in subset_stats:
            subset_stats[sub] = {"total": 0, "reviewed": 0, "errors": 0, "ok": 0}
        subset_stats[sub]["total"] += 1

        if verdict:
            n_reviewed += 1
            subset_stats[sub]["reviewed"] += 1
            if verdict in ("FIX", "DROP", "REJECT", "FAIL"):
                k_total += 1
                subset_stats[sub]["errors"] += 1
            elif verdict == "OK":
                subset_stats[sub]["ok"] += 1
            else:
                raise ValueError(f"Invalid reviewer_verdict '{verdict}' for id={r.get('id')}")

    cp_upper_1sided = clopper_pearson_upper(k_total, n_total, confidence=0.95, one_sided=True) if n_total > 0 else 0.0
    cp_upper_2sided = clopper_pearson_upper(k_total, n_total, confidence=0.95, one_sided=False) if n_total > 0 else 0.0

    flagged_subsets = sorted([sub for sub, st in subset_stats.items() if st["errors"] >= 2])
    accepted_subsets = sorted([sub for sub, st in subset_stats.items() if st["errors"] < 2])

    if n_reviewed < n_total:
        decision = "PENDING_HUMAN_REVIEW"
    elif k_total >= 7:
        decision = "REJECT_ALL"
    elif flagged_subsets:
        # Task H5 (T7): Any subset with >= 2 errors has all its llm_approved_only samples moved to flagged_for_human
        decision = "PARTIAL_FLAG_SUBSETS"
    else:
        decision = "ACCEPT_ALL"

    per_subset_cp = {}
    for sub, st in sorted(subset_stats.items()):
        sub_n = st["total"]
        sub_k = st["errors"]
        per_subset_cp[sub] = {
            **st,
            "cp_95_upper_1sided": round(clopper_pearson_upper(sub_k, sub_n, 0.95, True), 4) if sub_n > 0 else 0.0,
            "cp_95_upper_2sided": round(clopper_pearson_upper(sub_k, sub_n, 0.95, False), 4) if sub_n > 0 else 0.0,
        }

    return {
        "n_total": n_total,
        "n_reviewed": n_reviewed,
        "k_errors": k_total,
        "error_rate": round(k_total / n_total, 4) if n_total > 0 else 0.0,
        "clopper_pearson_95_upper": round(cp_upper_1sided, 4),
        "clopper_pearson_95_upper_two_sided": round(cp_upper_2sided, 4),
        "decision": decision,
        "flagged_subsets_ge_2_errors": flagged_subsets if decision == "PARTIAL_FLAG_SUBSETS" else (
            sorted(list(subset_stats.keys())) if decision == "REJECT_ALL" else []
        ),
        "accepted_subsets": accepted_subsets if decision == "PARTIAL_FLAG_SUBSETS" else (
            sorted(list(subset_stats.keys())) if decision == "ACCEPT_ALL" else []
        ),
        "subset_breakdown": per_subset_cp,
    }


def load_and_evaluate_csv(csv_path: str | Path) -> Dict[str, Any]:
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return evaluate_acceptance_rules(rows)


def main():
    parser = argparse.ArgumentParser(description="Import and evaluate acceptance_sample.csv")
    parser.add_argument("--input", default="evaluation/data/acceptance_sample.csv", help="Path to acceptance_sample.csv")
    args = parser.parse_args()

    res = load_and_evaluate_csv(args.input)
    print("=== ACCEPTANCE SAMPLE EVALUATION REPORT ===")
    print(f"Total samples (n): {res['n_total']} | Reviewed: {res['n_reviewed']} | Errors (k): {res['k_errors']}")
    print(f"Clopper-Pearson 95% Upper Bound (one-sided): {res['clopper_pearson_95_upper']*100:.2f}%")
    print(f"Clopper-Pearson 95% Upper Bound (two-sided): {res['clopper_pearson_95_upper_two_sided']*100:.2f}%")
    print(f"Decision: {res['decision']}")
    print("\nBreakdown by Subset:")
    for sub, st in sorted(res["subset_breakdown"].items()):
        print(f"  - {sub:<22}: {st['errors']}/{st['total']} errors (reviewed={st['reviewed']}, CP95_1s={st['cp_95_upper_1sided']*100:.1f}%)")


if __name__ == "__main__":
    main()
