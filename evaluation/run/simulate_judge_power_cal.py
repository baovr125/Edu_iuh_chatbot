#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cluster-Bootstrap Monte Carlo Power & Joint Gating Simulation on CAL (n=59, K_ci=30)
====================================================================================
Simulates correlated binary outcomes at the cluster_ci_id level on the actual CAL split
of eval_set_final.jsonl (59 samples, 30 K_ci clusters, 128 total facts, 42 N1 numeric facts,
31 N2 number-swap facts, 59 N5/N6 sample items).

Evaluates:
1. Gating Pass Probability (Sensitivity to accept a Good Judge, 1 - Type I error of gating)
2. Power to Reject a Degraded Judge (1 - Type II error when true performance drops below threshold)
3. Comparison of 4-Gate Joint Gating (G1: Baseline PRESENT >= 0.95, G2: N1+veto >= 0.90,
   G3: N2 Number Swap >= 0.80, G4: N6 Refusal / N5 Cross-Claim >= 0.95 / >= 0.85)
   under Point-Estimate gating vs. 95% Cluster-CI Lower-Bound gating.
"""

import os
import re
import json
import math
from collections import defaultdict
import random

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATASET_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "eval_set_final.jsonl")
SPLITS_PATH = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "splits_final.json")


def extract_nums(text: str):
    return re.findall(r"\b\d+(?:[.,]\d+)*\b", text or "")


def can_swap(text: str) -> bool:
    matches = list(re.finditer(r"\b\d+(?:[.,]\d+)*\b", text or ""))
    if len(matches) < 2:
        return False
    return any(x.group(0) != matches[0].group(0) for x in matches[1:])


def load_cal_cluster_sizes():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        samples = {obj["id"]: obj for obj in (json.loads(line) for line in f if line.strip())}
    with open(SPLITS_PATH, "r", encoding="utf-8") as f:
        splits = json.load(f)

    cal_ids = splits["cal_ids"]
    cal_samples = [samples[sid] for sid in cal_ids]

    clusters_baseline = defaultdict(int)
    clusters_n1 = defaultdict(int)
    clusters_n2 = defaultdict(int)
    clusters_n5_n6 = defaultdict(int)

    for s in cal_samples:
        cid = s["cluster_ci_id"]
        facts = s.get("atomic_facts") or []
        ans = s.get("ground_truth_answer") or ""
        clusters_n5_n6[cid] += 1
        for fact in facts:
            clusters_baseline[cid] += 1
            if extract_nums(fact):
                clusters_n1[cid] += 1
                if can_swap(ans):
                    clusters_n2[cid] += 1

    return {
        "G1_Baseline": list(clusters_baseline.values()),
        "G2_N1_Veto": list(clusters_n1.values()),
        "G3_N2_Swap": list(clusters_n2.values()),
        "G4_N6_Refusal": list(clusters_n5_n6.values()),
        "G4b_N5_CrossClaim": list(clusters_n5_n6.values()),
    }


def simulate_correlated_cluster_trial(cluster_sizes, p: float, icc: float, rng: random.Random):
    """
    Beta-Binomial / latent cluster probability model with mean p and intra-cluster correlation icc:
    - If icc <= 0: independent Bernoulli(p) for each item.
    - If icc > 0: Beta(alpha, beta) where alpha = p*(1/icc - 1), beta = (1-p)*(1/icc - 1).
    Returns list of cluster sums and total item mean.
    """
    total_succ = 0
    total_n = 0
    cluster_means = []
    if icc <= 1e-6 or p >= 0.9999 or p <= 0.0001:
        for m in cluster_sizes:
            s = sum(1 for _ in range(m) if rng.random() < p)
            total_succ += s
            total_n += m
            cluster_means.append((s, m))
    else:
        conc = (1.0 / icc) - 1.0
        alpha = max(1e-3, p * conc)
        beta = max(1e-3, (1.0 - p) * conc)
        for m in cluster_sizes:
            p_c = rng.betavariate(alpha, beta)
            s = sum(1 for _ in range(m) if rng.random() < p_c)
            total_succ += s
            total_n += m
            cluster_means.append((s, m))
    point_est = total_succ / total_n if total_n > 0 else 0.0
    return point_est, cluster_means


def cluster_bootstrap_ci_lower(cluster_pairs, n_boot: int = 400, rng: random.Random = None) -> float:
    k = len(cluster_pairs)
    if k <= 1:
        s = sum(x[0] for x in cluster_pairs)
        n = sum(x[1] for x in cluster_pairs)
        return s / n if n else 0.0
    means = []
    for _ in range(n_boot):
        chosen = [cluster_pairs[rng.randrange(k)] for _ in range(k)]
        s = sum(x[0] for x in chosen)
        n = sum(x[1] for x in chosen)
        means.append(s / n if n else 0.0)
    means.sort()
    idx = max(0, int(math.floor(0.025 * n_boot)))
    return means[idx]


def run_simulation(n_mc: int = 2000, seed: int = 31):
    rng = random.Random(seed)
    c_sizes = load_cal_cluster_sizes()

    print("=" * 88)
    print("CLUSTER-BOOTSTRAP MONTE CARLO POWER SIMULATION ON CAL SPLIT (n=59, K_ci=30)")
    print("=" * 88)
    for name, sizes in c_sizes.items():
        n_items = sum(sizes)
        k_clust = len(sizes)
        sum_m2 = sum(m * m for m in sizes)
        n_eff = (n_items * n_items) / sum_m2 if sum_m2 else 0.0
        print(f" - {name:20s}: n_items={n_items:3d}, K_clusters={k_clust:2d}, n_eff={n_eff:5.2f}, sizes={sizes}")

    # Thresholds for the 4 Gating Tests:
    # G1: Baseline PRESENT >= 0.95
    # G2: N1 Numeric Shift (with veto) >= 0.90
    # G3: N2 Number Swap (no veto) >= 0.80
    # G4: N6 Refusal Discrimination >= 0.95 (or N5 Cross-Claim >= 0.85)
    thresholds = {
        "G1_Baseline": 0.95,
        "G2_N1_Veto": 0.90,
        "G3_N2_Swap": 0.80,
        "G4_N6_Refusal": 0.95,
    }

    scenarios = [
        ("S1_Good_Judge_ICC_0.0", 0.0, {"G1_Baseline": 0.98, "G2_N1_Veto": 0.99, "G3_N2_Swap": 0.88, "G4_N6_Refusal": 0.98}),
        ("S2_Good_Judge_ICC_0.3", 0.3, {"G1_Baseline": 0.98, "G2_N1_Veto": 0.99, "G3_N2_Swap": 0.88, "G4_N6_Refusal": 0.98}),
        ("S3_Strong_Judge_ICC_0.3", 0.3, {"G1_Baseline": 0.99, "G2_N1_Veto": 0.995, "G3_N2_Swap": 0.90, "G4_N6_Refusal": 0.99}),
        ("S4_Bad_Judge_All_Drop10_ICC_0.3", 0.3, {"G1_Baseline": 0.85, "G2_N1_Veto": 0.80, "G3_N2_Swap": 0.65, "G4_N6_Refusal": 0.85}),
        ("S5_Bad_Judge_N2_Weak_ICC_0.3", 0.3, {"G1_Baseline": 0.98, "G2_N1_Veto": 0.99, "G3_N2_Swap": 0.65, "G4_N6_Refusal": 0.98}),
    ]

    results = {}
    print("\n--- SIMULATION RESULTS (N_MC = 2000 trials, Seed = 31) ---")
    for sc_name, icc, p_map in scenarios:
        single_pass_pt = defaultdict(int)
        single_pass_ci = defaultdict(int)
        joint_pass_pt = 0
        joint_pass_ci = 0

        for _ in range(n_mc):
            all_pt_ok = True
            all_ci_ok = True
            for g_key, thresh in thresholds.items():
                pt, pairs = simulate_correlated_cluster_trial(c_sizes[g_key], p_map[g_key], icc, rng)
                lo = cluster_bootstrap_ci_lower(pairs, n_boot=200, rng=rng)
                if pt >= thresh:
                    single_pass_pt[g_key] += 1
                else:
                    all_pt_ok = False
                if lo >= thresh:
                    single_pass_ci[g_key] += 1
                else:
                    all_ci_ok = False
            if all_pt_ok:
                joint_pass_pt += 1
            if all_ci_ok:
                joint_pass_ci += 1

        sc_res = {
            "icc": icc,
            "true_p": p_map,
            "point_estimate_gating": {
                g: round(single_pass_pt[g] / n_mc, 4) for g in thresholds
            },
            "joint_pass_rate_point_estimate": round(joint_pass_pt / n_mc, 4),
            "joint_reject_power_point_estimate": round(1.0 - (joint_pass_pt / n_mc), 4),
            "ci_lower_bound_gating": {
                g: round(single_pass_ci[g] / n_mc, 4) for g in thresholds
            },
            "joint_pass_rate_ci_lower": round(joint_pass_ci / n_mc, 4),
        }
        results[sc_name] = sc_res
        print(f"\nScenario: {sc_name} (ICC={icc})")
        print(f"  True p: {p_map}")
        print(f"  [Point-Estimate Gating >= Thresh] Single Pass: {sc_res['point_estimate_gating']} | Joint Pass: {sc_res['joint_pass_rate_point_estimate']:.4f} (Reject Power: {sc_res['joint_reject_power_point_estimate']:.4f})")
        print(f"  [95% CI-Lower Gating >= Thresh]   Single Pass: {sc_res['ci_lower_bound_gating']} | Joint Pass: {sc_res['joint_pass_rate_ci_lower']:.4f}")

    out_path = os.path.join(WORKSPACE_ROOT, "evaluation", "results", "cal_judge_power_simulation.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "cal_cluster_structure": {
                k: {"n_items": sum(v), "k_clusters": len(v), "sizes": v}
                for k, v in c_sizes.items()
            },
            "thresholds": thresholds,
            "scenarios": results
        }, f, ensure_ascii=False, indent=2)
    print(f"\nSaved power simulation output to: {out_path}")


if __name__ == "__main__":
    run_simulation()
