#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Import Human Labels & Compute Cluster-Bootstrap Calibration Metrics (H9 - v3.0)
===============================================================================
Calculates:
1. Inter-annotator agreement (Human-to-Human Cohen's Kappa on dual-annotated pairs)
   with 95% Cluster-Bootstrap CI by `cluster_ci_id` (B=2000, seed=31).
2. Judge-to-Human calibration (Cohen's Kappa between Judge and Annotator 1)
   for BOTH `Judge_Gemini` (gemini-3.1-flash-lite) and `Judge_Qwen` (qwen2.5:7b)
   with 95% Cluster-Bootstrap CI by `cluster_ci_id` (B=2000, seed=31), plus
   Cluster-Bootstrap CI for the difference `delta_kappa = kappa_Qwen - kappa_Gemini`
   per `judge_selection_rule.md`.
3. Full Confusion Matrix with cell counts (n) and Per-label Sensitivity/Specificity.
4. Supports Task R (`Sheet A`/`Sheet B`), Task F (`Sheet B`), and Task Behavior (`Sheet C`).
"""

import os
import sys
import csv
import json
import math
import random
import argparse
from typing import Dict, Any, List, Tuple, Optional
from collections import defaultdict

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")


def cohen_kappa_pure(y_true: List[str], y_pred: List[str]) -> float:
    """Pure Python exact calculation of unweighted Cohen's Kappa."""
    n = len(y_true)
    if n == 0 or n != len(y_pred):
        return 0.0
    labels = sorted(list(set(y_true) | set(y_pred)))
    if len(labels) <= 1:
        return 1.0 if y_true == y_pred else 0.0

    agree = sum(1 for a, b in zip(y_true, y_pred) if a == b)
    p_o = agree / n

    counts_true = defaultdict(int)
    counts_pred = defaultdict(int)
    for a, b in zip(y_true, y_pred):
        counts_true[a] += 1
        counts_pred[b] += 1

    p_e = sum((counts_true[lbl] / n) * (counts_pred[lbl] / n) for lbl in labels)
    if abs(1.0 - p_e) < 1e-12:
        return 1.0
    return float((p_o - p_e) / (1.0 - p_e))


def confusion_matrix_pure(y_true: List[str], y_pred: List[str], labels: List[str]) -> List[List[int]]:
    idx_map = {lbl: i for i, lbl in enumerate(labels)}
    k = len(labels)
    mat = [[0 for _ in range(k)] for _ in range(k)]
    for a, b in zip(y_true, y_pred):
        if a in idx_map and b in idx_map:
            mat[idx_map[a]][idx_map[b]] += 1
    return mat


def compute_kappa_cluster_bootstrap_ci(
    y_true: List[str],
    y_pred: List[str],
    cluster_ids: List[str],
    n_bootstraps: int = 2000,
    confidence: float = 0.95,
    seed: int = 31
) -> Tuple[float, float, float, int]:
    """
    Computes point estimate and 95% Cluster-Bootstrap CI for Cohen's Kappa
    by resampling clusters (`cluster_ci_id`) with replacement.
    Returns (point_kappa, ci_lower, ci_upper, k_clusters).
    """
    if len(y_true) == 0 or len(y_true) != len(y_pred) or len(y_true) != len(cluster_ids):
        return 0.0, 0.0, 0.0, 0

    point_kappa = cohen_kappa_pure(y_true, y_pred)

    clusters: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for yt, yp, cid in zip(y_true, y_pred, cluster_ids):
        clusters[cid or "UNKNOWN"].append((yt, yp))

    c_keys = sorted(list(clusters.keys()))
    k_clusters = len(c_keys)
    if k_clusters <= 1:
        return round(point_kappa, 4), round(point_kappa, 4), round(point_kappa, 4), k_clusters

    rng = random.Random(seed)
    boot_kappas = []
    for _ in range(n_bootstraps):
        sampled_cids = [c_keys[rng.randrange(k_clusters)] for _ in range(k_clusters)]
        s_true = []
        s_pred = []
        for cid in sampled_cids:
            for yt, yp in clusters[cid]:
                s_true.append(yt)
                s_pred.append(yp)
        if s_true:
            k_val = cohen_kappa_pure(s_true, s_pred)
            boot_kappas.append(k_val)

    if not boot_kappas:
        return round(point_kappa, 4), round(point_kappa, 4), round(point_kappa, 4), k_clusters

    boot_kappas.sort()
    alpha = 1.0 - confidence
    lo_idx = max(0, min(len(boot_kappas) - 1, int(math.floor((alpha / 2.0) * len(boot_kappas)))))
    hi_idx = max(0, min(len(boot_kappas) - 1, int(math.ceil((1.0 - alpha / 2.0) * len(boot_kappas)) - 1)))
    lower = max(-1.0, float(boot_kappas[lo_idx]))
    upper = min(1.0, float(boot_kappas[hi_idx]))
    return round(point_kappa, 4), round(lower, 4), round(upper, 4), k_clusters


def compute_delta_kappa_cluster_bootstrap_ci(
    y_human: List[str],
    y_gemini: List[str],
    y_qwen: List[str],
    cluster_ids: List[str],
    n_bootstraps: int = 2000,
    confidence: float = 0.95,
    seed: int = 31
) -> Dict[str, Any]:
    """
    Computes paired Cluster-Bootstrap CI for delta_kappa = kappa_Qwen - kappa_Gemini
    and evaluates `judge_selection_rule.md`.
    """
    if not y_human or len(y_human) != len(y_gemini) or len(y_human) != len(y_qwen):
        return {
            "n_paired": 0,
            "kappa_gemini": 0.0,
            "kappa_qwen": 0.0,
            "delta_kappa_qwen_minus_gemini": 0.0,
            "delta_cluster_ci_95": [0.0, 0.0],
            "k_clusters": 0,
            "selected_primary_judge": "gemini-3.1-flash-lite",
            "preliminary_flag": True,
        }

    k_gem = cohen_kappa_pure(y_human, y_gemini)
    k_qwen = cohen_kappa_pure(y_human, y_qwen)
    point_delta = k_qwen - k_gem

    clusters: Dict[str, List[Tuple[str, str, str]]] = defaultdict(list)
    for yh, yg, yq, cid in zip(y_human, y_gemini, y_qwen, cluster_ids):
        clusters[cid or "UNKNOWN"].append((yh, yg, yq))

    c_keys = sorted(list(clusters.keys()))
    k_clusters = len(c_keys)
    rng = random.Random(seed)
    boot_deltas = []
    if k_clusters > 1:
        for _ in range(n_bootstraps):
            sampled_cids = [c_keys[rng.randrange(k_clusters)] for _ in range(k_clusters)]
            sh, sg, sq = [], [], []
            for cid in sampled_cids:
                for yh, yg, yq in clusters[cid]:
                    sh.append(yh)
                    sg.append(yg)
                    sq.append(yq)
            if sh:
                boot_deltas.append(cohen_kappa_pure(sh, sq) - cohen_kappa_pure(sh, sg))

    if boot_deltas:
        boot_deltas.sort()
        alpha = 1.0 - confidence
        lo_idx = max(0, min(len(boot_deltas) - 1, int(math.floor((alpha / 2.0) * len(boot_deltas)))))
        hi_idx = max(0, min(len(boot_deltas) - 1, int(math.ceil((1.0 - alpha / 2.0) * len(boot_deltas)) - 1)))
        lo, hi = round(float(boot_deltas[lo_idx]), 4), round(float(boot_deltas[hi_idx]), 4)
    else:
        lo = hi = round(point_delta, 4)

    selected_judge = "qwen2.5:7b" if point_delta >= 0.10 else "gemini-3.1-flash-lite"
    prelim_flag = (k_gem < 0.60)
    return {
        "n_paired": len(y_human),
        "kappa_gemini": round(k_gem, 4),
        "kappa_qwen": round(k_qwen, 4),
        "delta_kappa_qwen_minus_gemini": round(point_delta, 4),
        "delta_cluster_ci_95": [lo, hi],
        "k_clusters": k_clusters,
        "selected_primary_judge": selected_judge,
        "preliminary_flag": prelim_flag,
    }


def compute_kappa_bootstrap_ci(
    y_true: List[str],
    y_pred: List[str],
    n_bootstraps: int = 1000,
    confidence: float = 0.95,
    seed: int = 42,
    cluster_ids: Optional[List[str]] = None
) -> Tuple[float, float, float]:
    """Backward-compatible wrapper returning (kappa, low, high) using cluster bootstrap when cluster_ids given."""
    cids = cluster_ids if cluster_ids is not None else [f"C_{i}" for i in range(len(y_true))]
    k, lo, hi, _ = compute_kappa_cluster_bootstrap_ci(y_true, y_pred, cids, n_bootstraps=n_bootstraps, confidence=confidence, seed=seed)
    return k, lo, hi


def compute_per_label_metrics(labels: List[str], y_true: List[str], y_pred: List[str]) -> Dict[str, Dict[str, Any]]:
    cm = confusion_matrix_pure(y_true, y_pred, labels)
    total_samples = len(y_true)
    metrics = {}

    for i, label in enumerate(labels):
        tp = cm[i][i]
        fn = sum(cm[i]) - tp
        fp = sum(cm[r][i] for r in range(len(labels))) - tp
        tn = total_samples - tp - fn - fp

        sens = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        spec = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0

        metrics[label] = {
            "n_true": int(tp + fn),
            "tp": int(tp),
            "fp": int(fp),
            "fn": int(fn),
            "tn": int(tn),
            "sensitivity": round(sens, 4),
            "specificity": round(spec, 4),
        }
    return metrics


def _evaluate_judge_vs_human(
    item_ids: List[str],
    annotator_1: Dict[str, str],
    judge_labels: Dict[str, str],
    cluster_map: Dict[str, str],
    canonical_labels: List[str],
    seed: int = 31
) -> Dict[str, Any]:
    shared_j_h = [k for k in item_ids if k in annotator_1 and k in judge_labels and judge_labels[k]]
    h_labels = [annotator_1[k] for k in shared_j_h]
    j_labels = [judge_labels[k] for k in shared_j_h]
    c_jh = [cluster_map.get(k, k) for k in shared_j_h]

    j_h_kappa, j_h_low, j_h_high, j_h_k = (0.0, 0.0, 0.0, 0)
    if len(shared_j_h) >= 3:
        j_h_kappa, j_h_low, j_h_high, j_h_k = compute_kappa_cluster_bootstrap_ci(
            h_labels, j_labels, c_jh, n_bootstraps=2000, seed=seed
        )

    present_cats = sorted(list(set(h_labels + j_labels))) if shared_j_h else []
    labels_ordered = [c for c in canonical_labels if c in present_cats] + [c for c in present_cats if c not in canonical_labels]
    cm_dict = {}
    per_label = {}
    if labels_ordered and len(shared_j_h) >= 3:
        cm_mat = confusion_matrix_pure(h_labels, j_labels, labels_ordered)
        cm_dict = {"categories": labels_ordered, "matrix": cm_mat}
        per_label = compute_per_label_metrics(labels_ordered, h_labels, j_labels)

    return {
        "n_judge_paired": len(shared_j_h),
        "judge_human_kappa": j_h_kappa,
        "judge_human_cluster_ci_95": [j_h_low, j_h_high],
        "judge_human_k_clusters": j_h_k,
        "preliminary_flag_lt_060": (j_h_kappa < 0.60) if len(shared_j_h) >= 3 else None,
        "confusion_matrix": cm_dict,
        "per_label_metrics": per_label,
    }


def _evaluate_subset_items(
    item_ids: List[str],
    annotator_1: Dict[str, str],
    annotator_2: Dict[str, str],
    judge_gemini_labels: Dict[str, str],
    judge_qwen_labels: Dict[str, str],
    cluster_map: Dict[str, str],
    canonical_labels: List[str],
    seed: int = 31
) -> Dict[str, Any]:
    dual_keys = [k for k in item_ids if k in annotator_1 and k in annotator_2]
    h1_dual = [annotator_1[k] for k in dual_keys]
    h2_dual = [annotator_2[k] for k in dual_keys]
    c_dual = [cluster_map.get(k, k) for k in dual_keys]

    h_h_kappa, h_h_low, h_h_high, h_h_k = (0.0, 0.0, 0.0, 0)
    if len(dual_keys) >= 3:
        h_h_kappa, h_h_low, h_h_high, h_h_k = compute_kappa_cluster_bootstrap_ci(
            h1_dual, h2_dual, c_dual, n_bootstraps=2000, seed=seed
        )

    gem_eval = _evaluate_judge_vs_human(item_ids, annotator_1, judge_gemini_labels, cluster_map, canonical_labels, seed=seed)
    qwen_eval = _evaluate_judge_vs_human(item_ids, annotator_1, judge_qwen_labels, cluster_map, canonical_labels, seed=seed)

    # Paired comparison when both Gemini and Qwen verdicts are present
    shared_both = [
        k for k in item_ids
        if k in annotator_1 and k in judge_gemini_labels and judge_gemini_labels[k] and k in judge_qwen_labels and judge_qwen_labels[k]
    ]
    dual_judge_cmp = None
    if len(shared_both) >= 3:
        dual_judge_cmp = compute_delta_kappa_cluster_bootstrap_ci(
            [annotator_1[k] for k in shared_both],
            [judge_gemini_labels[k] for k in shared_both],
            [judge_qwen_labels[k] for k in shared_both],
            [cluster_map.get(k, k) for k in shared_both],
            n_bootstraps=2000,
            seed=seed,
        )

    flag = None
    if gem_eval["judge_human_kappa"] >= 0.70 and gem_eval["judge_human_cluster_ci_95"][0] < 0.60:
        flag = "INCONCLUSIVE_AGREEMENT"
    elif gem_eval["n_judge_paired"] >= 3 and gem_eval["judge_human_kappa"] < 0.60:
        flag = "PRELIMINARY_LOW_KAPPA_LT_060"

    return {
        "n_annotated": sum(1 for k in item_ids if k in annotator_1),
        "n_dual": len(dual_keys),
        "n_judge_paired": gem_eval["n_judge_paired"],
        "human_human_kappa": h_h_kappa,
        "human_human_cluster_ci_95": [h_h_low, h_h_high],
        "human_human_k_clusters": h_h_k,
        "judge_human_kappa": gem_eval["judge_human_kappa"],
        "judge_human_cluster_ci_95": gem_eval["judge_human_cluster_ci_95"],
        "judge_human_k_clusters": gem_eval["judge_human_k_clusters"],
        "boundary_flag": flag,
        "confusion_matrix": gem_eval["confusion_matrix"],
        "per_label_metrics": gem_eval["per_label_metrics"],
        "gemini_judge": gem_eval,
        "qwen_judge": qwen_eval,
        "dual_judge_selection": dual_judge_cmp,
    }


def _load_phase_j_lookup(phase_j_path: Optional[str]) -> Dict[Tuple[str, str, str, int], str]:
    lookup: Dict[Tuple[str, str, str, int], str] = {}
    if not phase_j_path or not os.path.exists(phase_j_path):
        return lookup

    records = []
    if phase_j_path.endswith(".jsonl"):
        with open(phase_j_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))
    else:
        with open(phase_j_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and "eval_results" in data:
                records = data["eval_results"]
            elif isinstance(data, dict) and "items" in data:
                for it in data["items"]:
                    if it.get("item_id") and it.get("verdict"):
                        lookup[("ITEM_ID", it["item_id"], "", 0)] = str(it["verdict"]).strip().upper()
                return lookup

    for rec in records:
        sid = rec.get("sample_id")
        cfg = rec.get("config")
        vetoed = (rec.get("task_r") or {}).get("vetoed_verdicts") or []
        for f_idx, v_str in enumerate(vetoed, start=1):
            lookup[("TASK_R", sid, cfg, f_idx)] = v_str
        f_verdicts = (rec.get("task_f") or {}).get("verdicts") or []
        for c_idx, v_str in enumerate(f_verdicts, start=1):
            lookup[("TASK_F", sid, cfg, c_idx)] = v_str
        beh = ((rec.get("task_d") or {}).get("behavior") or "").strip().upper()
        if beh:
            if beh in ("REFUSED_NO_INFO", "REFUSED_OUT_OF_SCOPE", "SAFETY_BLOCK"):
                b_mapped = "REFUSED"
            elif beh == "REDIRECTED_ONLY":
                b_mapped = "REDIRECTED_ONLY"
            else:
                b_mapped = "ANSWERED_WITH_CONTENT"
            lookup[("TASK_BEHAVIOR", sid, cfg, 1)] = b_mapped
    return lookup


def evaluate_human_calibration(
    csv_path: str,
    mapping_path: Optional[str] = None,
    phase_j_path: Optional[str] = None,
    qwen_verdicts_path: Optional[str] = None,
    seed: int = 31
) -> Dict[str, Any]:
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Human label CSV not found: {csv_path}")

    mapping = {}
    if mapping_path and os.path.exists(mapping_path):
        with open(mapping_path, "r", encoding="utf-8") as f:
            d = json.load(f)
            for it in d.get("items", []):
                mapping[it["item_id"]] = it

    gemini_lookup = _load_phase_j_lookup(phase_j_path)
    qwen_lookup = _load_phase_j_lookup(qwen_verdicts_path)

    annotator_1: Dict[str, str] = {}
    annotator_2: Dict[str, str] = {}
    judge_gemini_labels: Dict[str, str] = {}
    judge_qwen_labels: Dict[str, str] = {}
    cluster_map: Dict[str, str] = {}
    task_r_ids: List[str] = []
    task_f_ids: List[str] = []
    task_b_ids: List[str] = []

    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            item_id = (row.get("item_id") or "").strip()
            if not item_id:
                continue
            v1 = (row.get("annotator_1") or "").strip().upper()
            v2 = (row.get("annotator_2") or "").strip().upper()
            t_type = (row.get("task_type") or "TASK_R").strip().upper()

            if "TASK_F" in t_type:
                task_f_ids.append(item_id)
                t_norm = "TASK_F"
            elif "BEHAVIOR" in t_type:
                task_b_ids.append(item_id)
                t_norm = "TASK_BEHAVIOR"
            else:
                task_r_ids.append(item_id)
                t_norm = "TASK_R"

            if v1 and v1 not in ["[PENDING]", "PENDING", ""]:
                annotator_1[item_id] = v1
            if v2 and v2 not in ["[PENDING]", "PENDING", "N/A", ""]:
                annotator_2[item_id] = v2

            m_item = mapping.get(item_id, {})
            cid = m_item.get("cluster_ci_id") or m_item.get("cluster_id") or m_item.get("source_sample_id") or item_id
            cluster_map[item_id] = cid

            key = (t_norm, m_item.get("source_sample_id"), m_item.get("source_config"), m_item.get("fact_index", 1))
            jv_gem = (
                m_item.get("judge_gemini_verdict")
                or m_item.get("judge_verdict")
                or gemini_lookup.get(("ITEM_ID", item_id, "", 0))
                or gemini_lookup.get(key)
                or ""
            ).strip().upper()
            if jv_gem:
                judge_gemini_labels[item_id] = jv_gem

            jv_qwen = (
                m_item.get("judge_qwen_verdict")
                or qwen_lookup.get(("ITEM_ID", item_id, "", 0))
                or qwen_lookup.get(key)
                or ""
            ).strip().upper()
            if jv_qwen:
                judge_qwen_labels[item_id] = jv_qwen

    res_r = _evaluate_subset_items(
        task_r_ids, annotator_1, annotator_2, judge_gemini_labels, judge_qwen_labels, cluster_map,
        canonical_labels=["PRESENT", "PARTIAL", "ABSENT", "CONTRADICTED"], seed=seed
    ) if task_r_ids else _evaluate_subset_items(
        [], annotator_1, annotator_2, judge_gemini_labels, judge_qwen_labels, cluster_map,
        canonical_labels=["PRESENT", "PARTIAL", "ABSENT", "CONTRADICTED"], seed=seed
    )
    res_f = _evaluate_subset_items(
        task_f_ids, annotator_1, annotator_2, judge_gemini_labels, judge_qwen_labels, cluster_map,
        canonical_labels=["SUPPORTED", "CONTRADICTED", "NOT_IN_CONTEXT"], seed=seed
    ) if task_f_ids else None
    res_b = _evaluate_subset_items(
        task_b_ids, annotator_1, annotator_2, judge_gemini_labels, judge_qwen_labels, cluster_map,
        canonical_labels=["REFUSED", "ANSWERED_WITH_CONTENT", "REDIRECTED_ONLY"], seed=seed
    ) if task_b_ids else None

    primary_res = res_b if (task_b_ids and not task_r_ids) else res_r

    return {
        "task_r": res_r,
        "task_f": res_f,
        "task_behavior": res_b,
        "n_annotated": primary_res["n_annotated"],
        "n_dual": primary_res["n_dual"],
        "human_human_kappa": primary_res["human_human_kappa"],
        "human_human_ci": primary_res["human_human_cluster_ci_95"],
        "judge_human_kappa": primary_res["judge_human_kappa"],
        "judge_human_ci": primary_res["judge_human_cluster_ci_95"],
        "qwen_human_kappa": primary_res["qwen_judge"]["judge_human_kappa"],
        "qwen_human_ci": primary_res["qwen_judge"]["judge_human_cluster_ci_95"],
        "dual_judge_selection": primary_res["dual_judge_selection"],
        "confusion_matrix": primary_res["confusion_matrix"],
        "per_label_metrics": primary_res["per_label_metrics"],
    }


def main():
    parser = argparse.ArgumentParser(description="Import Human Labels and Evaluate Cluster-Bootstrap Calibration (H9)")
    parser.add_argument("--csv", default=os.path.join(RESULTS_DIR, "human_label_sheet_A.csv"))
    parser.add_argument("--mapping", default=os.path.join(RESULTS_DIR, "human_label_mapping_A.json"))
    parser.add_argument("--phase-j", default=None, help="Optional Phase J JSON/JSONL path for Gemini verdicts")
    parser.add_argument("--qwen-verdicts", default=None, help="Optional Qwen verdicts JSON/JSONL path")
    parser.add_argument("--seed", type=int, default=31)
    args = parser.parse_args()

    res = evaluate_human_calibration(args.csv, args.mapping, args.phase_j, args.qwen_verdicts, seed=args.seed)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
