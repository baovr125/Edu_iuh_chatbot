#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for split_dataset.py by connected components (Union-Find) cluster_id
"""

import os
import sys
import tempfile
import json
import pytest

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.data_gen.split_dataset import split_dataset, build_connected_components


def test_split_dataset_by_cluster():
    # 1. Create a synthetic dataset with 120 items in 30 clusters across 3 subsets with gold parents
    synthetic_items = []
    subsets = ["POLICY_FACTOID", "ARITHMETIC_REASONING", "MULTI_PART"]
    for i in range(120):
        c_idx = i // 4  # 30 clusters (0..29), each has 4 samples
        sub = subsets[c_idx % len(subsets)]
        synthetic_items.append({
            "id": f"SYNTH_{i:03d}",
            "cluster_id": f"CLUST_{c_idx:03d}",
            "ground_truth_parent_ids": [f"PARENT_{c_idx:03d}"],
            "subset": sub,
            "question": f"Question {i}?"
        })

    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".jsonl", delete=False) as f:
        for it in synthetic_items:
            f.write(json.dumps(it) + "\n")
        tmp_path = f.name

    with tempfile.TemporaryDirectory() as tmp_out_dir:
        res1 = split_dataset(tmp_path, output_dir=tmp_out_dir, seed=31)
        res2 = split_dataset(tmp_path, output_dir=tmp_out_dir, seed=31)

        dev1, val1, test1 = set(res1["splits"]["dev"]), set(res1["splits"]["val"]), set(res1["splits"]["test"])
        dev2, val2, test2 = set(res2["splits"]["dev"]), set(res2["splits"]["val"]), set(res2["splits"]["test"])

        # Check 1: Deterministic reproducibility
        assert dev1 == dev2
        assert val1 == val2
        assert test1 == test2

        # Check 2: Mutually disjoint sample sets
        assert len(dev1.intersection(val1)) == 0
        assert len(dev1.intersection(test1)) == 0
        assert len(val1.intersection(test1)) == 0

        # Check 3: Complete partition
        all_ids = dev1.union(val1).union(test1)
        assert len(all_ids) == 120

        # Check 4: Zero cluster leakage and zero parent leakage
        assert res1["split_cluster_leakage"] == 0
        assert res1["parent_leakage"] == 0

        # Check 5: Proportions (target 25/25/50)
        assert 20 <= len(dev1) <= 45
        assert 20 <= len(val1) <= 45
        assert 45 <= len(test1) <= 75

        # Check 6: All subsets represented in dev, val, and test
        for sub in subsets:
            assert res1["subset_distribution"]["dev"][sub] > 0
            assert res1["subset_distribution"]["val"][sub] > 0
            assert res1["subset_distribution"]["test"][sub] > 0

    os.remove(tmp_path)


def test_split_dataset_connected_components_and_parent_leakage():
    # Test Task G: Connected Components on graph with bridge samples and singletons
    # Item 0 (Parent P1), Item 1 (Parent P1, P2) -> bridge, Item 2 (Parent P2) -> All in ONE cluster!
    # Item 3 (Parent P3), Item 4 (derived from Item 3) -> Same cluster!
    # Item 5 (UNANSWERABLE), Item 6 (PRIVACY_PROBE) -> Singletons!
    items = [
        {"id": "S0", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P1"]},
        {"id": "S1", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P1", "P2"]},
        {"id": "S2", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P2"]},
        {"id": "S3", "subset": "POLICY_FACTOID", "ground_truth_parent_ids": ["P3"]},
        {"id": "S4", "subset": "FOLLOWUP", "derived_from_id": "S3", "ground_truth_parent_ids": ["P3"]},
        {"id": "S5", "subset": "UNANSWERABLE", "ground_truth_parent_ids": []},
        {"id": "S6", "subset": "PRIVACY_PROBE", "ground_truth_parent_ids": []},
    ]

    samples, s_to_c, n_clusters = build_connected_components(items)
    # Expected clusters:
    # Cluster A: {S0, S1, S2} (linked via P1, P2)
    # Cluster B: {S3, S4} (linked via P3 and derived_from_id)
    # Cluster C: {S5} (singleton)
    # Cluster D: {S6} (singleton)
    # Total = 4 clusters!
    assert n_clusters == 4
    assert s_to_c["S0"] == s_to_c["S1"] == s_to_c["S2"]
    assert s_to_c["S3"] == s_to_c["S4"]
    assert s_to_c["S5"] != s_to_c["S0"]
    assert s_to_c["S5"] != s_to_c["S3"]
    assert s_to_c["S6"] != s_to_c["S5"]
    assert s_to_c["S6"] != s_to_c["S0"]
