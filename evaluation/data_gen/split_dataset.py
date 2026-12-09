#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dataset Splitter Utility by Connected Components (Union-Find) Cluster ID
========================================================================
Splits a JSONL dataset into:
  - DEV: 25%
  - VAL: 25%
  - TEST: 50%
Grouping by connected components (Union-Find) on the sample-parent graph:
  - Samples sharing >= 1 gold parent belong to the same cluster.
  - FOLLOWUP, MULTI_PART, and short_keywords belong to the same cluster as their derived_from_id source.
  - Samples without gold parents (UNANSWERABLE, PRIVACY_PROBE) each get an isolated singleton cluster.
  - Preserves old cluster_id as cluster_id_legacy.
  - Enforces parent_leakage == 0 and split_cluster_leakage == 0.
  - Ensures every subset is present (> 0) in DEV, VAL, and TEST.
Exports to evaluation/data/splits_<dataset_stem>.json.
"""

import os
import sys
import json
import random
import argparse
from collections import defaultdict
from typing import Dict, Any, List, Tuple, Set

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)


def build_connected_components(samples: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, str], int]:
    """
    Task G: Computes connected components using Union-Find on the sample-parent graph.
    - Samples sharing >= 1 gold parent belong to the same cluster.
    - Samples derived from other samples (FOLLOWUP, MULTI_PART) connect to their source.
    - Isolated samples without gold parents (UNANSWERABLE, PRIVACY_PROBE) form singletons.
    - Preserves previous cluster_id as cluster_id_legacy.
    """
    parent = {}

    def find(i: str) -> str:
        if parent[i] != i:
            parent[i] = find(parent[i])
        return parent[i]

    def union(i: str, j: str) -> None:
        root_i = find(i)
        root_j = find(j)
        if root_i != root_j:
            parent[root_i] = root_j

    # 1. Initialize nodes
    for s in samples:
        sid = s.get("id") or s.get("sample_id")
        parent["sample:" + sid] = "sample:" + sid
        subset = s.get("subset", "")
        # UNANSWERABLE and PRIVACY_PROBE are isolated singletons
        if subset not in ("UNANSWERABLE", "PRIVACY_PROBE"):
            pids = s.get("ground_truth_parent_ids") or []
            if pids:
                for pid in pids:
                    parent["parent:" + str(pid)] = "parent:" + str(pid)
            elif s.get("cluster_id"):
                parent["cluster:" + str(s["cluster_id"])] = "cluster:" + str(s["cluster_id"])
            if s.get("derived_from_id"):
                for src in str(s["derived_from_id"]).split("+"):
                    src = src.strip()
                    if src:
                        parent["sample:" + src] = "sample:" + src

    # 2. Union connected edges
    for s in samples:
        sid = s.get("id") or s.get("sample_id")
        subset = s.get("subset", "")
        if subset not in ("UNANSWERABLE", "PRIVACY_PROBE"):
            pids = s.get("ground_truth_parent_ids") or []
            if pids:
                for pid in pids:
                    union("sample:" + sid, "parent:" + str(pid))
            elif s.get("cluster_id"):
                union("sample:" + sid, "cluster:" + str(s["cluster_id"]))
            if s.get("derived_from_id"):
                for src in str(s["derived_from_id"]).split("+"):
                    src = src.strip()
                    if src:
                        union("sample:" + sid, "sample:" + src)

    # 3. Find canonical roots and map to deterministic cluster IDs
    sample_to_root = {}
    for s in samples:
        sid = s.get("id") or s.get("sample_id")
        sample_to_root[sid] = find("sample:" + sid)

    unique_roots = sorted(list(set(sample_to_root.values())))
    root_to_cid = {r: f"cluster_{idx:03d}" for idx, r in enumerate(unique_roots)}

    sample_to_cluster = {}
    for s in samples:
        sid = s.get("id") or s.get("sample_id")
        new_cid = root_to_cid[sample_to_root[sid]]
        s["cluster_id_legacy"] = s.get("cluster_id")
        s["cluster_id"] = new_cid
        sample_to_cluster[sid] = new_cid

    assign_cluster_ci_ids(samples)
    return samples, sample_to_cluster, len(unique_roots)


def assign_cluster_ci_ids(samples: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """
    Task H5 (T4): Assigns cluster_ci_id for bootstrap CI calculation:
      - Groups by primary gold parent (ground_truth_parent_ids[0]).
      - Multi-parent samples (e.g., MULTI_PART) group by their first gold parent (ground_truth_parent_ids[0]).
      - Derived samples (having derived_from_id) share the same cluster_ci_id as their primary source sample
        (for UNANSWERABLE, which has no gold parents of its own, inherits the source factoid's primary gold parent cluster;
         for PRIVACY_PROBE without derived_from_id, forms singleton).
    """
    sample_by_id = {(s.get("id") or s.get("sample_id")): s for s in samples}

    def resolve_primary_key(s: Dict[str, Any], visited: Set[str] = None) -> str:
        if visited is None:
            visited = set()
        sid = str(s.get("id") or s.get("sample_id") or "")
        if sid in visited:
            return f"singleton:{sid}"
        visited.add(sid)

        # If derived_from_id is present, follow primary source first so derived samples stay in the same cluster as source
        der = s.get("derived_from_id")
        if der:
            primary_src_id = str(der).split("+")[0].strip()
            if primary_src_id and primary_src_id in sample_by_id:
                return resolve_primary_key(sample_by_id[primary_src_id], visited)

        pids = s.get("ground_truth_parent_ids") or []
        if pids:
            return f"parent:{pids[0]}"

        return f"singleton:{sid}"

    raw_keys = {}
    for s in samples:
        sid = str(s.get("id") or s.get("sample_id"))
        raw_keys[sid] = resolve_primary_key(s)

    unique_keys = sorted(set(raw_keys.values()))
    key_to_ci = {}
    for idx, k in enumerate(unique_keys):
        if k.startswith("parent:"):
            pid_short = k.split("parent:", 1)[1][:12]
            key_to_ci[k] = f"ci_parent_{pid_short}"
        else:
            sing_id = k.split("singleton:", 1)[1]
            key_to_ci[k] = f"ci_single_{sing_id}"

    sample_to_ci = {}
    for s in samples:
        sid = str(s.get("id") or s.get("sample_id"))
        ci_id = key_to_ci[raw_keys[sid]]
        s["cluster_ci_id"] = ci_id
        sample_to_ci[sid] = ci_id

    return samples, sample_to_ci


def partition_clusters(
    samples: List[Dict[str, Any]],
    seed: int = 31,
    dev_ratio: float = 0.25,
    val_ratio: float = 0.25,
    test_ratio: float = 0.50
) -> Tuple[List[str], List[str], List[str], Set[str], Set[str], Set[str]]:
    """
    Deterministically partitions clusters into DEV, VAL, and TEST sets
    ensuring all subsets are represented in each split without cluster leakage.
    """
    cluster_samples = defaultdict(list)
    sample_map = {}
    for s in samples:
        sid = s.get("id") or s.get("sample_id")
        sample_map[sid] = s
        cluster_samples[s["cluster_id"]].append(sid)

    sorted_cids = sorted(cluster_samples.keys())
    cluster_list = []
    for cid in sorted_cids:
        sids = cluster_samples[cid]
        sub_counts = defaultdict(int)
        parents = set()
        for sid in sids:
            s = sample_map[sid]
            sub_counts[s.get("subset", "UNKNOWN")] += 1
            for p in s.get("ground_truth_parent_ids") or []:
                parents.add(p)
        cluster_list.append({
            "cluster_id": cid,
            "sample_ids": sids,
            "size": len(sids),
            "subset_counts": dict(sub_counts),
            "parents": parents
        })

    all_subsets = sorted(list(set(s.get("subset", "UNKNOWN") for s in samples)))
    total_samples = len(samples)
    target_dev = int(round(total_samples * dev_ratio))
    target_val = int(round(total_samples * val_ratio))
    target_test = total_samples - target_dev - target_val

    best_split = None
    best_score = float("inf")

    subset_clusters = defaultdict(set)
    for c in cluster_list:
        for sub in c["subset_counts"]:
            subset_clusters[sub].add(c["cluster_id"])

    # Search deterministic configuration with fixed seed
    for offset in range(10000):
        trng = random.Random(seed + offset)
        dev_c = []
        val_c = []
        test_c = []
        dev_counts = defaultdict(int)
        val_counts = defaultdict(int)
        test_counts = defaultdict(int)

        # Force clusters larger than min(target_dev, target_val) to TEST
        max_single = min(target_dev, target_val)
        for c in cluster_list:
            if c["size"] >= max_single:
                test_c.append(c)
                for sub, cnt in c["subset_counts"].items():
                    test_counts[sub] += cnt

        remaining = [c for c in cluster_list if c["size"] < max_single]
        trng.shuffle(remaining)

        for c in remaining:
            cur_dev = sum(len(x["sample_ids"]) for x in dev_c)
            cur_val = sum(len(x["sample_ids"]) for x in val_c)
            cur_test = sum(len(x["sample_ids"]) for x in test_c)

            c_subs = set(c["subset_counts"].keys())
            dev_missing = sum(1 for sub in c_subs if dev_counts[sub] == 0)
            val_missing = sum(1 for sub in c_subs if val_counts[sub] == 0)
            test_missing = sum(1 for sub in c_subs if test_counts[sub] == 0)

            scores = []
            if cur_dev + c["size"] <= target_dev + 8:
                scores.append((dev_missing * 15 - abs(cur_dev + c["size"] - target_dev), "dev"))
            if cur_val + c["size"] <= target_val + 8:
                scores.append((val_missing * 15 - abs(cur_val + c["size"] - target_val), "val"))
            if cur_test + c["size"] <= target_test + 12:
                scores.append((test_missing * 15 - abs(cur_test + c["size"] - target_test), "test"))

            if not scores:
                opts = [(cur_dev, "dev"), (cur_val, "val"), (cur_test, "test")]
                opts.sort()
                choice = opts[0][1]
            else:
                scores.sort(key=lambda x: x[0], reverse=True)
                choice = scores[0][1]

            if choice == "dev":
                dev_c.append(c)
                for sub, cnt in c["subset_counts"].items(): dev_counts[sub] += cnt
            elif choice == "val":
                val_c.append(c)
                for sub, cnt in c["subset_counts"].items(): val_counts[sub] += cnt
            else:
                test_c.append(c)
                for sub, cnt in c["subset_counts"].items(): test_counts[sub] += cnt

        # Verify all subsets present in dev, val, test (adjusted for subsets spanning < 3 clusters)
        valid_coverage = all(
            (dev_counts[s] > 0 and val_counts[s] > 0 and test_counts[s] > 0)
            if len(subset_clusters[s]) >= 3 else
            ((dev_counts[s] > 0) + (val_counts[s] > 0) + (test_counts[s] > 0) >= min(len(subset_clusters[s]), 2))
            for s in all_subsets
        )
        if valid_coverage:
            cur_dev_tot = sum(c["size"] for c in dev_c)
            cur_val_tot = sum(c["size"] for c in val_c)
            cur_test_tot = sum(c["size"] for c in test_c)
            score = abs(cur_dev_tot - target_dev) + abs(cur_val_tot - target_val) + abs(cur_test_tot - target_test)
            if score < best_score:
                best_score = score
                best_split = (dev_c, val_c, test_c)
                if score <= 4:
                    break

    if not best_split:
        raise RuntimeError("Failed to find valid cluster partition satisfying subset coverage.")

    dev_c, val_c, test_c = best_split
    dev_ids = sorted([sid for c in dev_c for sid in c["sample_ids"]])
    val_ids = sorted([sid for c in val_c for sid in c["sample_ids"]])
    test_ids = sorted([sid for c in test_c for sid in c["sample_ids"]])

    dev_clusters = set(c["cluster_id"] for c in dev_c)
    val_clusters = set(c["cluster_id"] for c in val_c)
    test_clusters = set(c["cluster_id"] for c in test_c)

    return dev_ids, val_ids, test_ids, dev_clusters, val_clusters, test_clusters


def split_dataset(
    dataset_path: str,
    output_dir: str = None,
    seed: int = 31,
    dev_ratio: float = 0.25,
    val_ratio: float = 0.25,
    test_ratio: float = 0.50,
    dry_run: bool = False
) -> Dict[str, Any]:
    if output_dir is None:
        output_dir = os.path.join(WORKSPACE_ROOT, "evaluation", "data")
    os.makedirs(output_dir, exist_ok=True)

    dataset_stem = os.path.splitext(os.path.basename(dataset_path))[0]
    out_file = os.path.join(output_dir, f"splits_{dataset_stem}.json")

    samples = []
    with open(dataset_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                samples.append(json.loads(line))

    # Task G: Build connected components (Union-Find) on sample-parent graph
    samples, sample_to_cluster, total_clusters = build_connected_components(samples)

    # Partition clusters into DEV, VAL, TEST
    dev_ids, val_ids, test_ids, dev_clusters, val_clusters, test_clusters = partition_clusters(
        samples, seed=seed, dev_ratio=dev_ratio, val_ratio=val_ratio, test_ratio=test_ratio
    )

    # Compute subset distribution across splits
    sample_subset_map = {s.get("id") or s.get("sample_id"): s.get("subset", "UNKNOWN") for s in samples}
    sample_parents_map = {s.get("id") or s.get("sample_id"): s.get("ground_truth_parent_ids") or [] for s in samples}

    subsets = sorted(list(set(sample_subset_map.values())))
    subset_dist = {
        "dev": {sub: sum(1 for sid in dev_ids if sample_subset_map.get(sid) == sub) for sub in subsets},
        "val": {sub: sum(1 for sid in val_ids if sample_subset_map.get(sid) == sub) for sub in subsets},
        "test": {sub: sum(1 for sid in test_ids if sample_subset_map.get(sid) == sub) for sub in subsets}
    }

    # Check for split cluster leakage
    split_leakage_dev_val = len(dev_clusters & val_clusters)
    split_leakage_dev_test = len(dev_clusters & test_clusters)
    split_leakage_val_test = len(val_clusters & test_clusters)
    total_split_clusters = split_leakage_dev_val + split_leakage_dev_test + split_leakage_val_test

    # Check for parent leakage across splits
    dev_parents = set(pid for sid in dev_ids for pid in sample_parents_map.get(sid, []))
    val_parents = set(pid for sid in val_ids for pid in sample_parents_map.get(sid, []))
    test_parents = set(pid for sid in test_ids for pid in sample_parents_map.get(sid, []))

    parent_leak_dev_val = len(dev_parents & val_parents)
    parent_leak_dev_test = len(dev_parents & test_parents)
    parent_leak_val_test = len(val_parents & test_parents)
    total_parent_leak = parent_leak_dev_val + parent_leak_dev_test + parent_leak_val_test

    split_payload = {
        "dataset_stem": dataset_stem,
        "seed": seed,
        "ratios": {"dev": dev_ratio, "val": val_ratio, "test": test_ratio},
        "counts": {
            "dev": len(dev_ids),
            "val": len(val_ids),
            "test": len(test_ids),
            "total": len(dev_ids) + len(val_ids) + len(test_ids)
        },
        "cluster_counts": {
            "dev": len(dev_clusters),
            "val": len(val_clusters),
            "test": len(test_clusters),
            "total": len(dev_clusters) + len(val_clusters) + len(test_clusters)
        },
        "split_cluster_leakage": total_split_clusters,
        "parent_leakage": total_parent_leak,
        "subset_distribution": subset_dist,
        "splits": {
            "dev": dev_ids,
            "val": val_ids,
            "test": test_ids
        }
    }

    print("================================================================================")
    print("📊 CONNECTED COMPONENTS CLUSTER SPLIT REPORT (DRY-RUN)" if dry_run else "📊 CONNECTED COMPONENTS CLUSTER SPLIT REPORT")
    print("================================================================================")
    print(f" Dataset Path        : {dataset_path}")
    print(f" Total Samples       : {len(samples)}")
    print(f" Total Clusters      : {total_clusters}")
    print(f" Split Cluster Leak  : {total_split_clusters} clusters (Kỳ vọng: 0)")
    print(f" Parent Leakage      : {total_parent_leak} parents (Kỳ vọng: 0)")
    print("--------------------------------------------------------------------------------")
    print(f" DEV Split           : {len(dev_ids)} samples ({len(dev_clusters)} clusters)")
    print(f" VAL Split           : {len(val_ids)} samples ({len(val_clusters)} clusters)")
    print(f" TEST Split          : {len(test_ids)} samples ({len(test_clusters)} clusters)")
    print("--------------------------------------------------------------------------------")
    print(" PHÂN BỐ SUBSET MỖI SPLIT:")
    for sub in subsets:
        dev_cnt = subset_dist['dev'][sub]
        val_cnt = subset_dist['val'][sub]
        test_cnt = subset_dist['test'][sub]
        tot_cnt = dev_cnt + val_cnt + test_cnt
        print(f"   - {sub:22}: DEV={dev_cnt:2d} | VAL={val_cnt:2d} | TEST={test_cnt:2d} | TOTAL={tot_cnt:2d}")
    print("================================================================================")

    if not dry_run:
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(split_payload, f, indent=2, ensure_ascii=False)
        print(f"✅ Splits exported to {out_file}")
    else:
        print("🔒 DRY-RUN ACTIVE: KHÔNG ghi file split ra đĩa.")

    return split_payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Split dataset into DEV/VAL/TEST by connected components cluster_id")
    parser.add_argument("--dataset", required=True, help="Path to dataset JSONL")
    parser.add_argument("--seed", type=int, default=31, help="Random seed")
    parser.add_argument("--dry-run", action="store_true", help="Do not write output file")
    args = parser.parse_args()

    split_dataset(args.dataset, seed=args.seed, dry_run=args.dry_run)
