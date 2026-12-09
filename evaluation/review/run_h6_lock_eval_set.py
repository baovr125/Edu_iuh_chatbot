#!/usr/bin/env python3
"""
Step P1 (Task H6): Lock Final Evaluation Dataset (eval_set_final.jsonl, splits_final.json, manifest.json)
Executes:
1. Confirms subset x source table for v1c_candidates.jsonl (n=230).
2. Audits all 24 FIX samples from needs_human_check_part1.csv (14) and part2.csv (10):
   - Verifies whether any sample has edited text applied with verified provenance in data columns vs only notes.
   - Marks 21 main-subset FIX samples as pending_fix (excluded from eval_set_final.jsonl) and 3 FOLLOWUP FIX samples as excluded_followup.
3. Excludes all DROP, llm_rejected (unless human_OK), FOLLOWUP, and out-of-scope samples.
4. Builds evaluation/data/eval_set_final.jsonl (n=242) with status, evidence_source, cluster_ci_id, cluster_id.
5. Builds evaluation/data/splits_final.json (CAL 25% / TEST 75% by connected components, seed 31) and verifies parent_leakage == 0.
6. Archives evaluation/manifest.json and writes updated evaluation/manifest.json and evaluation/data/eval_set_final_manifest.json.
"""

import os
import sys
import csv
import json
import shutil
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict
from typing import Dict, List, Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from evaluation.data_gen.split_dataset import (
    build_connected_components,
    assign_cluster_ci_ids,
)
from evaluation.review.run_h5_finalize import (
    compute_effective_n,
    partition_two_way_cal_test,
    compute_sha256,
    get_git_head,
)


def main():
    print("=== P1: KHÓA TẬP ĐÁNH GIÁ (eval_set_final.jsonl, splits_final.json, manifest.json) ===")

    # 1. Load v1c_candidates.jsonl (n=230) and verify subset x source table
    v1c_path = ROOT_DIR / "evaluation" / "data" / "v1c_candidates.jsonl"
    with open(v1c_path, "r", encoding="utf-8") as f:
        v1c_samples = [json.loads(line) for line in f if line.strip()]
    v1c_map = {s["id"]: s for s in v1c_samples}

    # Load human review CSVs (pre-review and reviewed)
    p1_path = ROOT_DIR / "evaluation" / "data" / "needs_human_check_part1.csv"
    p2_path = ROOT_DIR / "evaluation" / "data" / "needs_human_check_part2.csv"
    p1_pre_path = ROOT_DIR / "evaluation" / "data" / "archive" / "needs_human_check_part1_pre_review.csv"
    p2_pre_path = ROOT_DIR / "evaluation" / "data" / "archive" / "needs_human_check_part2_pre_review.csv"
    acc_path = ROOT_DIR / "evaluation" / "data" / "acceptance_sample.csv"
    rules_path = ROOT_DIR / "evaluation_context" / "protocols" / "main_table_exclusion_rules.md"

    with open(p1_path, "r", encoding="utf-8-sig") as f:
        p1_rows = {r["id"]: r for r in csv.DictReader(f)}
    with open(p2_path, "r", encoding="utf-8-sig") as f:
        p2_rows = {r["id"]: r for r in csv.DictReader(f)}
    with open(p1_pre_path, "r", encoding="utf-8-sig") as f:
        p1_pre = {r["id"]: r for r in csv.DictReader(f)}
    with open(p2_pre_path, "r", encoding="utf-8-sig") as f:
        p2_pre = {r["id"]: r for r in csv.DictReader(f)}

    # Table 1A: v1c=230 breakdown (as built in H5 prior to applying part1/part2 verdicts)
    print("\n--- BẢNG 1A: SUBSET x NGUỒN CHO v1c_candidates.jsonl (n=230, TRƯỚC KHI ÁP NHÃN PART1/PART2) ---")
    print(f"{'Subset':<22} | {'approved_both':>13} | {'human_OK_p1/p2*':>15} | {'llm_approved_old':>16} | {'factoid_moi_T3':>14} | {'Total v1c':>9}")
    print("-" * 102)
    v1c_table = defaultdict(Counter)
    for s in v1c_samples:
        sub = s["subset"]
        st = s["status"]
        is_h5 = bool(s.get("is_h5_expanded"))
        if st == "approved_both":
            v1c_table[sub]["approved_both"] += 1
        elif is_h5:
            v1c_table[sub]["factoid_moi"] += 1
        else:
            v1c_table[sub]["llm_approved_old"] += 1
        # Also track how many inside v1c were marked OK in part2
        if s["id"] in p2_rows and p2_rows[s["id"]]["reviewer_verdict"] == "OK":
            v1c_table[sub]["in_v1c_and_p2_OK"] += 1

    tot_v1c = Counter()
    for sub in sorted(v1c_table.keys()):
        c = v1c_table[sub]
        row_tot = c["approved_both"] + c["llm_approved_old"] + c["factoid_moi"]
        for k in "approved_both in_v1c_and_p2_OK llm_approved_old factoid_moi".split():
            tot_v1c[k] += c[k]
        tot_v1c["total"] += row_tot
        ok_note = f"0 ({c['in_v1c_and_p2_OK']} in p2)" if c["in_v1c_and_p2_OK"] else "0"
        print(f"{sub:<22} | {c['approved_both']:>13} | {ok_note:>15} | {c['llm_approved_old']:>16} | {c['factoid_moi']:>14} | {row_tot:>9}")
    print("-" * 102)
    tot_ok_note = f"0 ({tot_v1c['in_v1c_and_p2_OK']} in p2)"
    print(f"{'TOTAL (v1c=230)':<22} | {tot_v1c['approved_both']:>13} | {tot_ok_note:>15} | {tot_v1c['llm_approved_old']:>16} | {tot_v1c['factoid_moi']:>14} | {tot_v1c['total']:>9}")

    # 2. Audit all 24 FIX samples
    print("\n--- BẢNG KIỂM TOÁN 24 MẪU FIX (14 PART1 + 10 PART2) ---")
    fix_audit = []
    for part_label, cur_map, pre_map in [("part1", p1_rows, p1_pre), ("part2", p2_rows, p2_pre)]:
        for sid, r in cur_map.items():
            if r["reviewer_verdict"] == "FIX":
                pre_r = pre_map[sid]
                cols_edited = any(
                    r[col] != pre_r[col]
                    for col in ("câu hỏi", "đáp án đánh số S1..Sn", "facts", "evidence_spans")
                )
                has_note_suggestion = "Đề xuất sửa:" in r["notes"]
                sub = r["subset"]
                in_v1c = sid in v1c_map
                if sub == "FOLLOWUP":
                    disp = "excluded_followup"
                elif cols_edited:
                    disp = "fixed_with_provenance"
                else:
                    disp = "pending_fix"
                fix_audit.append({
                    "id": sid,
                    "part": part_label,
                    "subset": sub,
                    "error_type": r["error_type"],
                    "in_v1c_230": in_v1c,
                    "data_columns_edited": cols_edited,
                    "has_note_suggestion": has_note_suggestion,
                    "provenance_verified": False,
                    "disposition": disp,
                    "notes": r["notes"]
                })
                print(
                    f"  {sid} ({part_label}, {sub:<19}) | in_v1c={str(in_v1c):<5} | "
                    f"cols_edited={str(cols_edited):<5} | note_suggest={str(has_note_suggestion):<5} | "
                    f"provenance_verified=False | -> {disp}"
                )

    n_fix_total = len(fix_audit)
    n_fix_edited_provenance = sum(1 for x in fix_audit if x["provenance_verified"])
    n_fix_pending = sum(1 for x in fix_audit if x["disposition"] == "pending_fix")
    n_fix_followup = sum(1 for x in fix_audit if x["disposition"] == "excluded_followup")
    print(f"Tổng FIX: {n_fix_total} | Đã sửa vào cột dữ liệu có provenance: {n_fix_edited_provenance} | pending_fix (loại khỏi bảng chính): {n_fix_pending} | FOLLOWUP (loại): {n_fix_followup}")

    # 3. Assemble eval_set_final.jsonl from all 284 candidate records (224 orig + 60 T3 expanded)
    with open(ROOT_DIR / "evaluation" / "review" / "phase_2_review_results.jsonl", "r", encoding="utf-8") as f:
        orig_samples = [json.loads(line) for line in f if line.strip()]
    with open(ROOT_DIR / "evaluation" / "data" / "h5_expanded_factoids.jsonl", "r", encoding="utf-8") as f:
        exp_samples = [json.loads(line) for line in f if line.strip()]
    with open(ROOT_DIR / "evaluation" / "data" / "v1_human_edits_strict.csv", "r", encoding="utf-8") as f:
        strict_type3_ids = {row["id"] for row in csv.DictReader(f)}

    all_candidates = orig_samples + exp_samples
    final_samples = []
    excluded_summary = Counter()
    source_table_final = defaultdict(Counter)

    for s in all_candidates:
        sid = s["id"]
        sub = s["subset"]
        is_h5 = bool(s.get("is_h5_expanded"))

        # Rule 1: Exclude FOLLOWUP
        if sub == "FOLLOWUP":
            excluded_summary["excluded_followup"] += 1
            continue

        # Rule 2: Exclude out-of-scope contest/news
        if sid in {"IUH_V1_0077", "IUH_V1_0084", "IUH_V1_0105", "IUH_V1_0177"} or s.get("flag_news_or_contest"):
            excluded_summary["excluded_out_of_scope"] += 1
            continue

        # Rule 3: Check human verdicts in part1 and part2
        human_part = None
        human_verdict = None
        if sid in p1_rows:
            human_part = "part1"
            human_verdict = p1_rows[sid]["reviewer_verdict"]
        elif sid in p2_rows:
            human_part = "part2"
            human_verdict = p2_rows[sid]["reviewer_verdict"]

        if human_verdict == "DROP":
            excluded_summary["dropped_by_human"] += 1
            continue
        if human_verdict == "FIX":
            excluded_summary["pending_fix"] += 1
            continue

        # Rule 4: Determine inclusion and evidence_source
        rec = dict(s)
        if human_verdict == "OK":
            rec["status"] = f"human_approved_{human_part}"
            rec["evidence_source"] = "human_OK_từ_part1/part2"
            rec["human_review_part"] = human_part
            rec["human_review_notes"] = (p1_rows[sid]["notes"] if human_part == "part1" else p2_rows[sid]["notes"])
            source_table_final[sub]["human_OK_part1_part2"] += 1
            if is_h5:
                source_table_final[sub]["human_OK_is_t3_factoid"] += 1
            final_samples.append(rec)
        elif sid in v1c_map:
            if not is_h5 and sid not in strict_type3_ids and v1c_map[sid]["status"] == "approved_both":
                rec["status"] = "approved_both"
                rec["evidence_source"] = "approved_both"
                source_table_final[sub]["approved_both"] += 1
            elif is_h5:
                rec["status"] = "llm_approved_only"
                rec["evidence_source"] = "factoid mới"
                source_table_final[sub]["factoid_moi"] += 1
            else:
                rec["status"] = "llm_approved_only"
                rec["evidence_source"] = "llm_approved_only đã chấp nhận"
                source_table_final[sub]["llm_approved_old"] += 1
            final_samples.append(rec)
        else:
            excluded_summary["excluded_other_unapproved"] += 1

    print("\n--- TỔNG KẾT PHÂN LOẠI TOÀN BỘ 284 MẪU ---")
    print(f"  Đưa vào eval_set_final.jsonl: {len(final_samples)}")
    for k, v in sorted(excluded_summary.items()):
        print(f"  Loại ({k}): {v}")
    print(f"  Tổng kiểm tra: {len(final_samples) + sum(excluded_summary.values())} / {len(all_candidates)}")

    print("\n--- BẢNG 1B: SUBSET x NGUỒN CHO eval_set_final.jsonl (n=242, SAU KHI KHÓA) ---")
    print(f"{'Subset':<22} | {'approved_both':>13} | {'human_OK_p1/p2':>14} | {'llm_approved_old':>16} | {'factoid_moi_T3*':>15} | {'Total Final':>11}")
    print("-" * 102)
    tot_fin = Counter()
    for sub in sorted(source_table_final.keys()):
        c = source_table_final[sub]
        row_tot = c["approved_both"] + c["human_OK_part1_part2"] + c["llm_approved_old"] + c["factoid_moi"]
        for k in "approved_both human_OK_part1_part2 llm_approved_old factoid_moi human_OK_is_t3_factoid".split():
            tot_fin[k] += c[k]
        tot_fin["total"] += row_tot
        f_str = f"{c['factoid_moi']}" + (f" (+{c['human_OK_is_t3_factoid']} OK)" if c["human_OK_is_t3_factoid"] else "")
        print(f"{sub:<22} | {c['approved_both']:>13} | {c['human_OK_part1_part2']:>14} | {c['llm_approved_old']:>16} | {f_str:>15} | {row_tot:>11}")
    print("-" * 102)
    tot_f_str = f"{tot_fin['factoid_moi']} (+{tot_fin['human_OK_is_t3_factoid']} OK)"
    print(f"{'TOTAL (final=242)':<22} | {tot_fin['approved_both']:>13} | {tot_fin['human_OK_part1_part2']:>14} | {tot_fin['llm_approved_old']:>16} | {tot_f_str:>15} | {tot_fin['total']:>11}")

    # 4. Assign connected components (cluster_id) and primary parent CI clusters (cluster_ci_id)
    final_samples, comp_clusters, _ = build_connected_components(final_samples)
    final_samples, ci_clusters = assign_cluster_ci_ids(final_samples)

    # Sort deterministically by ID
    final_samples.sort(key=lambda x: x["id"])

    eval_final_path = ROOT_DIR / "evaluation" / "data" / "eval_set_final.jsonl"
    with open(eval_final_path, "w", encoding="utf-8") as f:
        for s in final_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"\nWrote {len(final_samples)} samples to {eval_final_path} (SHA256: {compute_sha256(eval_final_path)})")

    # 5. Partition CAL 25% / TEST 75% by connected components (seed 31) and verify parent_leakage == 0
    # To also ensure zero cluster_ci_id leakage (where UNANSWERABLE singletons share derived_from_id with a factoid),
    # we co-assign UNANSWERABLE singleton clusters with their source cluster_ci_id if present.
    cal_ids, test_ids = partition_two_way_cal_test(final_samples, cal_ratio=0.25, seed=31)
    cal_set = set(cal_ids)
    test_set = set(test_ids)

    # Align any UNANSWERABLE singleton whose cluster_ci_id appears in non-UNANSWERABLE samples
    non_unans_cal_ci = {s["cluster_ci_id"] for s in final_samples if s["subset"] != "UNANSWERABLE" and s["id"] in cal_set}
    non_unans_test_ci = {s["cluster_ci_id"] for s in final_samples if s["subset"] != "UNANSWERABLE" and s["id"] in test_set}
    unans_by_ci = defaultdict(list)
    for s in final_samples:
        if s["subset"] == "UNANSWERABLE":
            unans_by_ci[s["cluster_ci_id"]].append(s["id"])

    for ci_id, u_sids in sorted(unans_by_ci.items()):
        if ci_id in non_unans_cal_ci:
            for sid in u_sids:
                cal_set.add(sid)
                test_set.discard(sid)
        elif ci_id in non_unans_test_ci:
            for sid in u_sids:
                test_set.add(sid)
                cal_set.discard(sid)
        else:
            # Keep all UNANSWERABLE sharing the same ci_id in the same split
            if u_sids[0] in cal_set:
                for sid in u_sids:
                    cal_set.add(sid)
                    test_set.discard(sid)
            else:
                for sid in u_sids:
                    test_set.add(sid)
                    cal_set.discard(sid)

    cal_ids = sorted(cal_set)
    test_ids = sorted(test_set)

    cal_parents = {
        pid
        for s in final_samples if s["id"] in cal_set
        for pid in (s.get("ground_truth_parent_ids") or [])
    }
    test_parents = {
        pid
        for s in final_samples if s["id"] in test_set
        for pid in (s.get("ground_truth_parent_ids") or [])
    }
    parent_leakage = sorted(cal_parents.intersection(test_parents))

    cal_cids = {s["cluster_id"] for s in final_samples if s["id"] in cal_set}
    test_cids = {s["cluster_id"] for s in final_samples if s["id"] in test_set}
    cluster_id_leakage = sorted(cal_cids.intersection(test_cids))

    cal_ci_ids = {s["cluster_ci_id"] for s in final_samples if s["id"] in cal_set}
    test_ci_ids = {s["cluster_ci_id"] for s in final_samples if s["id"] in test_set}
    cluster_ci_leakage = sorted(cal_ci_ids.intersection(test_ci_ids))

    assert len(parent_leakage) == 0, f"Parent leakage detected: {parent_leakage}"
    assert len(cluster_id_leakage) == 0, f"cluster_id leakage detected: {cluster_id_leakage}"

    print("\n--- BẢNG CỤM (n, K, n_eff) VÀ PHÂN HOẠCH CAL 25% / TEST 75% TRÊN eval_set_final.jsonl ---")
    print(f"{'Subset':<22} | {'n':>4} | {'K_ci':>5} | {'n_eff_ci':>8} | {'K_cc':>5} | {'n_eff_cc':>8} | {'CAL_n':>6} | {'CAL_K_ci':>8} | {'TEST_n':>6} | {'TEST_K_ci':>9}")
    print("-" * 105)
    subset_stats = {}
    for sub in sorted({s["subset"] for s in final_samples}):
        sub_s = [s for s in final_samples if s["subset"] == sub]
        ci_cnts = list(Counter(s["cluster_ci_id"] for s in sub_s).values())
        cc_cnts = list(Counter(s["cluster_id"] for s in sub_s).values())
        cal_sub = [s for s in sub_s if s["id"] in cal_set]
        test_sub = [s for s in sub_s if s["id"] in test_set]
        cal_k_ci = len({s["cluster_ci_id"] for s in cal_sub})
        test_k_ci = len({s["cluster_ci_id"] for s in test_sub})
        st_obj = {
            "n": len(sub_s),
            "K_cluster_ci": len(ci_cnts),
            "n_eff_cluster_ci": round(compute_effective_n(ci_cnts), 2),
            "K_conn_comp": len(cc_cnts),
            "n_eff_conn_comp": round(compute_effective_n(cc_cnts), 2),
            "cal_n": len(cal_sub),
            "cal_K_ci": cal_k_ci,
            "test_n": len(test_sub),
            "test_K_ci": test_k_ci,
        }
        subset_stats[sub] = st_obj
        print(
            f"{sub:<22} | {st_obj['n']:>4} | {st_obj['K_cluster_ci']:>5} | {st_obj['n_eff_cluster_ci']:>8.2f} | "
            f"{st_obj['K_conn_comp']:>5} | {st_obj['n_eff_conn_comp']:>8.2f} | {st_obj['cal_n']:>6} | "
            f"{st_obj['cal_K_ci']:>8} | {st_obj['test_n']:>6} | {st_obj['test_K_ci']:>9}"
        )

    all_ci_cnts = list(Counter(s["cluster_ci_id"] for s in final_samples).values())
    all_cc_cnts = list(Counter(s["cluster_id"] for s in final_samples).values())
    tot_k_ci = len(all_ci_cnts)
    tot_neff_ci = round(compute_effective_n(all_ci_cnts), 2)
    tot_k_cc = len(all_cc_cnts)
    tot_neff_cc = round(compute_effective_n(all_cc_cnts), 2)
    print("-" * 105)
    print(
        f"{'TOTAL (eval_set_final)':<22} | {len(final_samples):>4} | {tot_k_ci:>5} | {tot_neff_ci:>8.2f} | "
        f"{tot_k_cc:>5} | {tot_neff_cc:>8.2f} | {len(cal_ids):>6} | "
        f"{len(cal_ci_ids):>8} | {len(test_ids):>6} | {len(test_ci_ids):>9}"
    )
    print(
        f"\nKiểm tra rò rỉ CAL/TEST: parent_leakage={len(parent_leakage)} "
        f"(CAL parents={len(cal_parents)}, TEST parents={len(test_parents)}), "
        f"cluster_id_leakage={len(cluster_id_leakage)}, cluster_ci_id_leakage={len(cluster_ci_leakage)}"
    )

    # Save splits_final.json
    splits_final_obj = {
        "dataset": "evaluation/data/eval_set_final.jsonl",
        "dataset_sha256": compute_sha256(eval_final_path),
        "split_scheme": "Option_B_two_way_connected_components_CAL_25_TEST_75",
        "seed": 31,
        "cal_ratio_target": 0.25,
        "test_ratio_target": 0.75,
        "usage_policy": {
            "judge_and_reviewer_calibration": "CAL_ONLY (25%)",
            "config_comparison_retrieval_cache_e2e": "ALL (CAL+TEST, 100%) with separate TEST (75%) column reported",
            "bootstrap_ci_unit": "cluster_ci_id"
        },
        "leakage_checks": {
            "cal_unique_parents": len(cal_parents),
            "test_unique_parents": len(test_parents),
            "parent_leakage_count": len(parent_leakage),
            "parent_leakage_ids": parent_leakage,
            "cluster_id_leakage_count": len(cluster_id_leakage),
            "cluster_ci_id_leakage_count": len(cluster_ci_leakage)
        },
        "counts": {
            "total_samples": len(final_samples),
            "cal_samples": len(cal_ids),
            "test_samples": len(test_ids),
            "cal_clusters_conn_comp": len(cal_cids),
            "test_clusters_conn_comp": len(test_cids),
            "cal_clusters_ci": len(cal_ci_ids),
            "test_clusters_ci": len(test_ci_ids),
            "by_subset": subset_stats
        },
        "cal_ids": cal_ids,
        "test_ids": test_ids
    }
    splits_final_path = ROOT_DIR / "evaluation" / "data" / "splits_final.json"
    with open(splits_final_path, "w", encoding="utf-8") as f:
        json.dump(splits_final_obj, f, indent=2, ensure_ascii=False)
    print(f"Wrote {splits_final_path} (SHA256: {compute_sha256(splits_final_path)})")

    # 6. Archive previous manifest.json and write updated manifest.json
    manifest_path = ROOT_DIR / "evaluation" / "manifest.json"
    archive_dir = ROOT_DIR / "evaluation" / "data" / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    if manifest_path.exists():
        shutil.copy2(manifest_path, archive_dir / "manifest_pre_H6.json")

    manifest_obj = {
        "dataset_version": "eval_set_final_v1_h6",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_head": get_git_head(),
        "exclusion_protocol_path": "evaluation_context/protocols/main_table_exclusion_rules.md",
        "exclusion_protocol_sha256": compute_sha256(rules_path),
        "v1c_230_source_table": {sub: dict(c) for sub, c in v1c_table.items()},
        "eval_set_final_source_table": {sub: dict(c) for sub, c in source_table_final.items()},
        "fix_samples_audit_24": {
            "total_fix_verdicts": n_fix_total,
            "edited_with_provenance": n_fix_edited_provenance,
            "pending_fix_excluded_from_main": n_fix_pending,
            "followup_excluded": n_fix_followup,
            "samples": fix_audit
        },
        "excluded_counts_from_284_pool": dict(excluded_summary),
        "counts_and_clusters_by_subset": subset_stats,
        "totals": {
            "n": len(final_samples),
            "K_cluster_ci": tot_k_ci,
            "n_eff_cluster_ci": tot_neff_ci,
            "K_conn_comp": tot_k_cc,
            "n_eff_conn_comp": tot_neff_cc,
            "cal_n": len(cal_ids),
            "cal_K_ci": len(cal_ci_ids),
            "test_n": len(test_ids),
            "test_K_ci": len(test_ci_ids),
            "parent_leakage_count": len(parent_leakage)
        },
        "artifacts": {
            "eval_set_final_jsonl": {
                "path": "evaluation/data/eval_set_final.jsonl",
                "sha256": compute_sha256(eval_final_path),
                "rows": len(final_samples)
            },
            "splits_final_json": {
                "path": "evaluation/data/splits_final.json",
                "sha256": compute_sha256(splits_final_path)
            },
            "v1c_candidates_jsonl": {
                "path": "evaluation/data/v1c_candidates.jsonl",
                "sha256": compute_sha256(v1c_path),
                "rows": len(v1c_samples)
            },
            "needs_human_check_part1_csv": {
                "path": "evaluation/data/needs_human_check_part1.csv",
                "sha256": compute_sha256(p1_path),
                "rows": len(p1_rows)
            },
            "needs_human_check_part2_csv": {
                "path": "evaluation/data/needs_human_check_part2.csv",
                "sha256": compute_sha256(p2_path),
                "rows": len(p2_rows)
            },
            "acceptance_sample_csv": {
                "path": "evaluation/data/acceptance_sample.csv",
                "sha256": compute_sha256(acc_path),
                "rows": 60
            }
        }
    }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_obj, f, indent=2, ensure_ascii=False)
    eval_manifest_copy = ROOT_DIR / "evaluation" / "data" / "eval_set_final_manifest.json"
    with open(eval_manifest_copy, "w", encoding="utf-8") as f:
        json.dump(manifest_obj, f, indent=2, ensure_ascii=False)
    print(f"Wrote {manifest_path} (SHA256: {compute_sha256(manifest_path)})")


if __name__ == "__main__":
    main()
