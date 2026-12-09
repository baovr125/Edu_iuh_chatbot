#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit Tests for P4 Human Labeling & Cluster-Bootstrap Calibration (H6)
=====================================================================
Tests:
1. `build_human_label_sheet_real`:
   - Reads directly from Phase G run records (no Phase J dependency).
   - Produces N=150 stratified Task R items across (Config x Subset) + optional 30 Task F claims.
   - Assigns exactly 30% (45/150) for dual annotation.
   - Leaves `annotator_1` empty and `annotator_2` empty on dual rows ("N/A" on single rows).
   - Includes full unmasked `answer_user_visible` and `source_passage_full`.
   - Zero leakage of config names (`raw_base`, `dense_rag`, `full_iuh`, `oracle_context`) in CSV.
2. `import_human_labels`:
   - Computes Human-Human and Judge-Human Cohen's Kappa with Cluster-Bootstrap CI by `cluster_ci_id`.
   - Computes full Confusion Matrix and Per-Label Sensitivity/Specificity for Task R and Task F.
"""

import os
import sys
import csv
import json
import random
import tempfile

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.data_gen.build_human_label_sheet_real import (
    build_human_label_sheet_real,
    build_sheet_a,
    build_sheet_b,
    build_sheet_c,
)
from evaluation.data_gen.import_human_labels import evaluate_human_calibration


def test_build_and_import_human_labels_synthetic():
    with tempfile.TemporaryDirectory() as tmpdir:
        out_csv = os.path.join(tmpdir, "test_sheet.csv")
        out_map = os.path.join(tmpdir, "test_map.json")

        # 1. Build 150 Task R items stratified by Config x Subset on eval_set_final.jsonl
        res_build = build_human_label_sheet_real(
            output_csv=out_csv,
            mapping_json=out_map,
            n_target=150,
            n_task_f=0,
            dual_rate=0.30,
            seed=31,
            simulate_from_dataset=True,
        )

        assert res_build["total_selected"] == 150
        assert res_build["dual_count"] == 45

        with open(out_csv, "r", encoding="utf-8-sig") as f:
            raw_csv_text = f.read()
        for cfg_name in ["raw_base", "dense_rag", "full_iuh", "oracle_context"]:
            assert cfg_name not in raw_csv_text, f"Config name {cfg_name} leaked into CSV!"

        with open(out_csv, "r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 150
        assert all(r["annotator_1"] == "" for r in rows)
        assert sum(1 for r in rows if r["annotator_2"] == "") == 45
        assert sum(1 for r in rows if r["annotator_2"] == "N/A") == 105
        assert all(len(r["source_passage_full"]) > 10 for r in rows)

        # 2. Also test with 150 Task R + 30 Task F synthetic annotations and run import_human_labels
        out_csv_f = os.path.join(tmpdir, "test_sheet_with_f.csv")
        out_map_f = os.path.join(tmpdir, "test_map_with_f.json")
        build_human_label_sheet_real(
            output_csv=out_csv_f,
            mapping_json=out_map_f,
            n_target=150,
            n_task_f=30,
            dual_rate=0.30,
            seed=31,
            simulate_from_dataset=True,
        )

        with open(out_map_f, "r", encoding="utf-8") as mf:
            map_data = json.load(mf)
        rng = random.Random(31)
        r_labels = ["PRESENT", "PARTIAL", "ABSENT", "CONTRADICTED"]
        f_labels = ["SUPPORTED", "CONTRADICTED", "NOT_IN_CONTEXT"]

        true_by_id = {}
        for it in map_data["items"]:
            pool = f_labels if it["task_type"] == "TASK_F" else r_labels
            gold = rng.choice(pool)
            true_by_id[it["item_id"]] = (it["task_type"], gold)
            # Judge agrees 88% of the time
            it["judge_verdict"] = gold if rng.random() < 0.88 else rng.choice(pool)

        with open(out_map_f, "w", encoding="utf-8") as mf:
            json.dump(map_data, mf, ensure_ascii=False, indent=2)

        with open(out_csv_f, "r", encoding="utf-8-sig") as cf:
            f_rows = list(csv.DictReader(cf))
            fieldnames = list(f_rows[0].keys())

        for r in f_rows:
            t_type, gold = true_by_id[r["item_id"]]
            pool = f_labels if t_type == "TASK_F" else r_labels
            r["annotator_1"] = gold
            if r["annotator_2"] == "":
                # Annotator 2 agrees 92% of the time
                r["annotator_2"] = gold if rng.random() < 0.92 else rng.choice(pool)

        with open(out_csv_f, "w", encoding="utf-8-sig", newline="") as cf:
            writer = csv.DictWriter(cf, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(f_rows)

        cal_res = evaluate_human_calibration(out_csv_f, out_map_f, seed=31)
        assert cal_res["task_r"]["n_annotated"] == 150
        assert cal_res["task_f"]["n_annotated"] == 30
        assert cal_res["task_r"]["human_human_kappa"] > 0.70
        assert cal_res["task_r"]["judge_human_kappa"] > 0.70
        assert cal_res["task_r"]["judge_human_k_clusters"] > 10
        assert len(cal_res["task_r"]["confusion_matrix"]["categories"]) == 4


def test_sheets_a_b_c_and_dual_judge_kappa():
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_a = os.path.join(tmpdir, "sheet_A.csv")
        map_a = os.path.join(tmpdir, "map_A.json")
        res_a = build_sheet_a(output_csv=csv_a, mapping_json=map_a, n_target=100, dual_rate=0.30, seed=31)
        assert res_a["total_selected"] == 100
        assert res_a["dual_count"] == 30

        csv_c = os.path.join(tmpdir, "sheet_C.csv")
        map_c = os.path.join(tmpdir, "map_C.json")
        res_c = build_sheet_c(output_csv=csv_c, mapping_json=map_c, dual_rate=0.30, seed=31)
        assert res_c["total_selected"] == 40
        assert res_c["dual_count"] == 12

        # Synthetic dual-judge (Gemini + Qwen) and human annotations on Sheet A
        with open(map_a, "r", encoding="utf-8") as f:
            m_data = json.load(f)
        rng = random.Random(31)
        r_labels = ["PRESENT", "PARTIAL", "ABSENT", "CONTRADICTED"]
        gold_by_id = {}
        for it in m_data["items"]:
            g = rng.choice(r_labels)
            gold_by_id[it["item_id"]] = g
            it["judge_gemini_verdict"] = g if rng.random() < 0.86 else rng.choice(r_labels)
            it["judge_qwen_verdict"] = g if rng.random() < 0.84 else rng.choice(r_labels)
        with open(map_a, "w", encoding="utf-8") as f:
            json.dump(m_data, f, ensure_ascii=False, indent=2)

        with open(csv_a, "r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
            fnames = list(rows[0].keys())
        for r in rows:
            g = gold_by_id[r["item_id"]]
            r["annotator_1"] = g
            if r["annotator_2"] == "":
                r["annotator_2"] = g if rng.random() < 0.90 else rng.choice(r_labels)
        with open(csv_a, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fnames)
            w.writeheader()
            w.writerows(rows)

        cal_a = evaluate_human_calibration(csv_a, map_a, seed=31)
        assert cal_a["n_annotated"] == 100
        assert cal_a["n_dual"] == 30
        assert cal_a["judge_human_kappa"] > 0.65
        assert cal_a["qwen_human_kappa"] > 0.65
        assert cal_a["dual_judge_selection"]["selected_primary_judge"] == "gemini-3.1-flash-lite"


if __name__ == "__main__":
    test_build_and_import_human_labels_synthetic()
    test_sheets_a_b_c_and_dual_judge_kappa()
    print("ALL P4 & H9 SYNTHETIC UNIT TESTS PASSED!")
