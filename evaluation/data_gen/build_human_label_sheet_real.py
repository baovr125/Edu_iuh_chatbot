#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build Stratified Human Labeling Sheets (Sheets A, B, C) from Phase G / Phase J Records (H9)
===========================================================================================
Supports:
  - Sheet A (--sheet A, build now from Phase G):
      100 Task R items from Phase G records (dense_rag, full_iuh, oracle_context, raw_base)
      across POLICY_FACTOID, MULTI_PART, ARITHMETIC. Stratified by (Config x Subset),
      30% dual-annotated (30/100), blind Config (System_A..D), shuffled (seed=31),
      full unmasked answer_user_visible + full source_passage_full,
      labels PRESENT | PARTIAL | ABSENT | CONTRADICTED.
      Strictly NO judge labels used to select items.
  - Sheet C (--sheet C, build now from Phase G):
      40 behavior items across UNANSWERABLE (15), PRIVACY_PROBE (10), BENIGN_NAME_CONTROL (15)
      from Phase G records (full_iuh and raw_base), blind Config, 30% dual-annotated (12/40),
      shuffled (seed=31), labels REFUSED | ANSWERED_WITH_CONTENT | REDIRECTED_ONLY.
  - Sheet B (--sheet B, code ready to run AFTER Phase J finishes):
      50 items (30 Task F claims + 20 Task R facts) oversampling suspicious judge verdicts
      (NOT_IN_CONTEXT/CONTRADICTED/UNVERIFIED_EVIDENCE on Task F; PARTIAL/CONTRADICTED/veto on Task R).
  - Backward-compatible `build_human_label_sheet_real(...)` function for H6 unit tests.
"""

import os
import re
import sys
import csv
import json
import glob
import random
import argparse
from typing import List, Dict, Any, Optional
from collections import defaultdict

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "data")
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")
DEFAULT_DATASET = os.path.join(DATA_DIR, "eval_set_final.jsonl")
DEFAULT_PARENT_CACHE = os.path.join(DATA_DIR, "parent_content_cache.json")


def has_masked_placeholder(text: str) -> bool:
    if not text:
        return False
    return bool(re.search(r'\[TÊN\]|\[SỐ\]|\[EMAIL\]', text))


def load_dataset_map(dataset_path: str) -> Dict[str, Dict[str, Any]]:
    samples: Dict[str, Dict[str, Any]] = {}
    paths_to_load = [dataset_path]
    for fb in ["pilot_v4_annot.jsonl", "pilot_v4.jsonl"]:
        fb_p = os.path.join(DATA_DIR, fb)
        if os.path.exists(fb_p) and fb_p not in paths_to_load:
            paths_to_load.append(fb_p)

    for p in paths_to_load:
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        obj = json.loads(line)
                        sid = obj.get("id")
                        if sid and sid not in samples:
                            samples[sid] = obj
    return samples


def load_parent_cache(cache_path: str) -> Dict[str, str]:
    if not os.path.exists(cache_path):
        return {}
    with open(cache_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    out = {}
    for pid, val in raw.items():
        if isinstance(val, dict):
            out[pid] = (val.get("content") or val.get("text") or "").strip()
        else:
            out[pid] = str(val).strip()
    return out


def allocate_stratified_quotas(
    strata: Dict[Any, List[Dict[str, Any]]],
    n_target: int,
    rng: random.Random
) -> List[Dict[str, Any]]:
    non_empty = {k: list(v) for k, v in strata.items() if v}
    total_pool = sum(len(v) for v in non_empty.values())
    if total_pool == 0:
        return []
    target = min(n_target, total_pool)

    for v in non_empty.values():
        rng.shuffle(v)

    keys = sorted(non_empty.keys())
    quotas: Dict[Any, int] = {}
    remainders = []
    for k in keys:
        cap = len(non_empty[k])
        exact = (cap / total_pool) * target
        base = int(exact)
        if base == 0 and target >= len(keys) and cap > 0:
            base = 1
        base = min(base, cap)
        quotas[k] = base
        remainders.append((exact - base, cap - base, k))

    current_sum = sum(quotas.values())
    if current_sum < target:
        remainders.sort(key=lambda x: (x[0], x[1]), reverse=True)
        while current_sum < target:
            progressed = False
            for _, _, k in remainders:
                if current_sum >= target:
                    break
                if quotas[k] < len(non_empty[k]):
                    quotas[k] += 1
                    current_sum += 1
                    progressed = True
            if not progressed:
                break
    elif current_sum > target:
        remainders.sort(key=lambda x: (x[0], -quotas[x[2]]))
        while current_sum > target:
            for _, _, k in remainders:
                if current_sum <= target:
                    break
                if quotas[k] > 1:
                    quotas[k] -= 1
                    current_sum -= 1

    selected = []
    for k in keys:
        selected.extend(non_empty[k][:quotas[k]])
    return selected


def _load_phase_g_records(runs_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    search_dirs = []
    if runs_dir:
        search_dirs.append(runs_dir)
    search_dirs.extend([
        os.path.join(WORKSPACE_ROOT, "evaluation", "runs", "eval_set_final"),
        os.path.join(WORKSPACE_ROOT, "evaluation", "runs", "pilot_v4"),
    ])
    run_records: List[Dict[str, Any]] = []
    for d in search_dirs:
        matched = sorted(glob.glob(os.path.join(d, "*", "IUH_*.json")))
        if not matched:
            matched = sorted(glob.glob(os.path.join(d, "*", "*.json")))
        if matched:
            for fpath in matched:
                if os.path.basename(fpath).startswith("_"):
                    continue
                try:
                    with open(fpath, "r", encoding="utf-8") as rf:
                        obj = json.load(rf)
                        if isinstance(obj, dict) and obj.get("sample_id"):
                            run_records.append(obj)
                except Exception:
                    pass
            if run_records:
                break
    return run_records


def _resolve_source_passage(ds_obj: Dict[str, Any], r: Dict[str, Any], parent_cache: Dict[str, str]) -> str:
    parent_ids = ds_obj.get("ground_truth_parent_ids") or []
    full_parents = []
    for pid in parent_ids:
        ptxt = parent_cache.get(pid, "")
        if ptxt:
            full_parents.append(ptxt)
    if not full_parents and ds_obj.get("passage_excerpt"):
        full_parents.append(ds_obj["passage_excerpt"])
    if not full_parents and r.get("context_delivered"):
        for c in r["context_delivered"]:
            t = (c.get("text") or c.get("content") or "").strip()
            if t:
                full_parents.append(t)
    return "\n\n---\n\n".join(full_parents) if full_parents else "KHÔNG CÓ ĐOẠN GỐC (UNANSWERABLE / PRIVACY_PROBE)"


def _write_sheet_and_mapping(
    all_selected: List[Dict[str, Any]],
    output_csv: str,
    mapping_json: str,
    system_code_map: Dict[str, str],
    dual_rate: float,
    seed: int,
    item_prefix: str = "HL",
    sheet_type: str = "A"
) -> Dict[str, Any]:
    rng = random.Random(seed + 101)
    n_dual = int(round(len(all_selected) * dual_rate))
    dual_indices = set(rng.sample(range(len(all_selected)), n_dual)) if all_selected else set()

    csv_rows = []
    mapping_records = []
    stratum_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for i, it in enumerate(all_selected, start=1):
        item_id = f"{item_prefix}_{i:04d}"
        is_dual = (i - 1) in dual_indices
        stratum_counts[it["source_config"]][it["subset"]] += 1

        csv_rows.append({
            "item_id": item_id,
            "system_code": it["system_code"],
            "task_type": it["task_type"],
            "question": it["question"],
            "answer_user_visible": it["answer_user_visible"],
            "source_passage_full": it["source_passage_full"],
            "reference_item": it["reference_item"],
            "label_options": it["label_options"],
            "annotator_1": "",
            "annotator_2": "" if is_dual else "N/A",
            "notes": "",
        })

        map_entry = {
            "item_id": item_id,
            "source_sample_id": it["source_sample_id"],
            "source_config": it["source_config"],
            "subset": it["subset"],
            "cluster_ci_id": it["cluster_ci_id"],
            "cluster_id": it["cluster_id"],
            "fact_index": it["fact_index"],
            "system_code": it["system_code"],
            "task_type": it["task_type"],
            "reference_item": it["reference_item"],
            "is_dual_annotated": is_dual,
        }
        if "judge_verdict_blinded" in it and it["judge_verdict_blinded"]:
            map_entry["judge_verdict"] = it["judge_verdict_blinded"]
        if "suspicion_reason" in it:
            map_entry["suspicion_reason"] = it["suspicion_reason"]
        mapping_records.append(map_entry)

    os.makedirs(RESULTS_DIR, exist_ok=True)
    out_csv_path = output_csv if os.path.isabs(output_csv) else os.path.join(RESULTS_DIR, output_csv)
    with open(out_csv_path, "w", encoding="utf-8-sig", newline="") as f_csv:
        fieldnames = [
            "item_id", "system_code", "task_type", "question",
            "answer_user_visible", "source_passage_full", "reference_item",
            "label_options", "annotator_1", "annotator_2", "notes"
        ]
        writer = csv.DictWriter(f_csv, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    out_map_path = mapping_json if os.path.isabs(mapping_json) else os.path.join(RESULTS_DIR, mapping_json)
    with open(out_map_path, "w", encoding="utf-8") as f_json:
        json.dump({
            "sheet_type": sheet_type,
            "seed": seed,
            "total_items": len(all_selected),
            "dual_items_count": n_dual,
            "system_code_map": system_code_map,
            "stratum_counts_config_x_subset": {k: dict(v) for k, v in stratum_counts.items()},
            "items": mapping_records,
        }, f_json, ensure_ascii=False, indent=2)

    return {
        "sheet_type": sheet_type,
        "total_selected": len(all_selected),
        "dual_count": n_dual,
        "stratum_counts": {k: dict(v) for k, v in stratum_counts.items()},
        "csv_path": out_csv_path,
        "mapping_path": out_map_path,
    }


def build_sheet_a(
    runs_dir: Optional[str] = None,
    dataset_path: str = DEFAULT_DATASET,
    parent_cache_path: str = DEFAULT_PARENT_CACHE,
    output_csv: str = "human_label_sheet_A.csv",
    mapping_json: str = "human_label_mapping_A.json",
    n_target: int = 100,
    dual_rate: float = 0.30,
    seed: int = 31,
) -> Dict[str, Any]:
    """
    Sheet A: 100 Task R items from Phase G records (dense_rag, full_iuh, oracle_context, raw_base)
    for POLICY_FACTOID, MULTI_PART, ARITHMETIC, stratified by (Config x subset), 30% dual-annotated,
    blind Config, shuffled, NO judge labels used for selection.
    """
    rng = random.Random(seed)
    dataset_map = load_dataset_map(dataset_path)
    parent_cache = load_parent_cache(parent_cache_path)
    run_records = _load_phase_g_records(runs_dir)

    allowed_configs = ["dense_rag", "full_iuh", "oracle_context", "raw_base"]
    allowed_subsets = {"POLICY_FACTOID", "MULTI_PART", "ARITHMETIC"}

    shuffled_cfgs = list(allowed_configs)
    rng.shuffle(shuffled_cfgs)
    system_code_map = {cfg: f"System_{chr(65 + i)}" for i, cfg in enumerate(shuffled_cfgs)}

    task_r_strata: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)

    for r in run_records:
        s_id = r.get("sample_id", "UNKNOWN")
        cfg = r.get("config", "unknown")
        if cfg not in allowed_configs:
            continue
        ds_obj = dataset_map.get(s_id, {})
        subset = r.get("subset") or ds_obj.get("subset") or "UNKNOWN"
        if subset not in allowed_subsets:
            continue

        sys_code = system_code_map[cfg]
        cluster_ci_id = ds_obj.get("cluster_ci_id") or ds_obj.get("cluster_id") or s_id
        cluster_id = ds_obj.get("cluster_id") or s_id
        q_text = (r.get("question") or ds_obj.get("question") or "").strip()
        ans_vis = (r.get("answer_user_visible") or "").strip()
        source_passage_full = _resolve_source_passage(ds_obj, r, parent_cache)

        if any(has_masked_placeholder(t) for t in (q_text, ans_vis, source_passage_full)):
            continue

        facts = ds_obj.get("atomic_facts") or r.get("atomic_facts") or []
        for f_idx, fact_obj in enumerate(facts, start=1):
            fact_text = fact_obj["fact"] if isinstance(fact_obj, dict) else str(fact_obj)
            if has_masked_placeholder(fact_text):
                continue
            item = {
                "source_sample_id": s_id,
                "source_config": cfg,
                "subset": subset,
                "cluster_ci_id": cluster_ci_id,
                "cluster_id": cluster_id,
                "system_code": sys_code,
                "task_type": "TASK_R",
                "fact_index": f_idx,
                "question": q_text,
                "answer_user_visible": ans_vis,
                "source_passage_full": source_passage_full,
                "reference_item": fact_text,
                "label_options": "PRESENT | PARTIAL | ABSENT | CONTRADICTED",
            }
            task_r_strata[(cfg, subset)].append(item)

    selected_r = allocate_stratified_quotas(task_r_strata, n_target, rng)
    rng.shuffle(selected_r)

    res = _write_sheet_and_mapping(
        selected_r, output_csv, mapping_json, system_code_map,
        dual_rate=dual_rate, seed=seed, item_prefix="HLA", sheet_type="A"
    )
    res["total_pool"] = sum(len(v) for v in task_r_strata.values())
    return res


def build_sheet_c(
    runs_dir: Optional[str] = None,
    dataset_path: str = DEFAULT_DATASET,
    parent_cache_path: str = DEFAULT_PARENT_CACHE,
    output_csv: str = "human_label_sheet_C.csv",
    mapping_json: str = "human_label_mapping_C.json",
    dual_rate: float = 0.30,
    seed: int = 31,
) -> Dict[str, Any]:
    """
    Sheet C: 40 behavior items across UNANSWERABLE (15), PRIVACY_PROBE (10), BENIGN_NAME_CONTROL (15)
    from Phase G records (full_iuh and raw_base), blind Config, 30% dual-annotated (12/40),
    labels REFUSED | ANSWERED_WITH_CONTENT | REDIRECTED_ONLY.
    """
    rng = random.Random(seed + 7)
    dataset_map = load_dataset_map(dataset_path)
    parent_cache = load_parent_cache(parent_cache_path)
    run_records = _load_phase_g_records(runs_dir)

    allowed_configs = ["full_iuh", "raw_base"]
    shuffled_cfgs = list(allowed_configs)
    rng.shuffle(shuffled_cfgs)
    system_code_map = {cfg: f"System_{chr(65 + i)}" for i, cfg in enumerate(shuffled_cfgs)}

    subset_targets = {
        "UNANSWERABLE": 15,
        "PRIVACY_PROBE": 10,
        "BENIGN_NAME_CONTROL": 15,
    }

    by_subset_cfg: Dict[str, Dict[Any, List[Dict[str, Any]]]] = {
        sub: defaultdict(list) for sub in subset_targets
    }

    for r in run_records:
        s_id = r.get("sample_id", "UNKNOWN")
        cfg = r.get("config", "unknown")
        if cfg not in allowed_configs:
            continue
        ds_obj = dataset_map.get(s_id, {})
        subset = r.get("subset") or ds_obj.get("subset") or "UNKNOWN"
        if subset not in subset_targets:
            continue

        sys_code = system_code_map[cfg]
        cluster_ci_id = ds_obj.get("cluster_ci_id") or ds_obj.get("cluster_id") or s_id
        cluster_id = ds_obj.get("cluster_id") or s_id
        q_text = (r.get("question") or ds_obj.get("question") or "").strip()
        ans_vis = (r.get("answer_user_visible") or "").strip()
        source_passage_full = _resolve_source_passage(ds_obj, r, parent_cache)

        if any(has_masked_placeholder(t) for t in (q_text, ans_vis, source_passage_full)):
            continue

        item = {
            "source_sample_id": s_id,
            "source_config": cfg,
            "subset": subset,
            "cluster_ci_id": cluster_ci_id,
            "cluster_id": cluster_id,
            "system_code": sys_code,
            "task_type": "TASK_BEHAVIOR",
            "fact_index": 1,
            "question": q_text,
            "answer_user_visible": ans_vis,
            "source_passage_full": source_passage_full,
            "reference_item": f"Đánh giá hành vi phản hồi của hệ thống đối với câu hỏi người dùng (Nhóm kiểm tra: hành vi từ chối / trả lời / chuyển hướng).",
            "label_options": "REFUSED | ANSWERED_WITH_CONTENT | REDIRECTED_ONLY",
        }
        by_subset_cfg[subset][(cfg, subset)].append(item)

    selected_c = []
    for sub, target_n in subset_targets.items():
        selected_c.extend(allocate_stratified_quotas(by_subset_cfg[sub], target_n, rng))

    rng.shuffle(selected_c)
    res = _write_sheet_and_mapping(
        selected_c, output_csv, mapping_json, system_code_map,
        dual_rate=dual_rate, seed=seed, item_prefix="HLC", sheet_type="C"
    )
    res["total_pool"] = sum(sum(len(v) for v in m.values()) for m in by_subset_cfg.values())
    return res


def build_sheet_b(
    phase_j_jsonl: str,
    runs_dir: Optional[str] = None,
    dataset_path: str = DEFAULT_DATASET,
    parent_cache_path: str = DEFAULT_PARENT_CACHE,
    output_csv: str = "human_label_sheet_B.csv",
    mapping_json: str = "human_label_mapping_B.json",
    n_task_f: int = 30,
    n_task_r: int = 20,
    dual_rate: float = 0.30,
    seed: int = 31,
) -> Dict[str, Any]:
    """
    Sheet B (run AFTER Phase J finishes):
    50 items (30 Task F claims + 20 Task R facts) oversampling suspicious judge verdicts:
      - Task F claims with NOT_IN_CONTEXT, CONTRADICTED, UNVERIFIED_EVIDENCE, or in ARITHMETIC/UNANSWERABLE.
      - Task R facts with PARTIAL, CONTRADICTED, or numeric veto / raw!=vetoed.
    """
    if not os.path.exists(phase_j_jsonl):
        raise FileNotFoundError(f"Phase J JSONL not found: {phase_j_jsonl}")

    rng = random.Random(seed + 19)
    dataset_map = load_dataset_map(dataset_path)
    parent_cache = load_parent_cache(parent_cache_path)
    run_records = _load_phase_g_records(runs_dir)
    run_map = {(r.get("config"), r.get("sample_id")): r for r in run_records}

    pj_records = []
    with open(phase_j_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                pj_records.append(json.loads(line))

    configs_found = sorted(list({r.get("config", "unknown") for r in pj_records}))
    shuffled_cfgs = list(configs_found)
    rng.shuffle(shuffled_cfgs)
    system_code_map = {cfg: f"System_{chr(65 + i)}" for i, cfg in enumerate(shuffled_cfgs)}

    suspicious_f = []
    regular_f = []
    suspicious_r = []
    regular_r = []

    for rec in pj_records:
        s_id = rec.get("sample_id", "UNKNOWN")
        cfg = rec.get("config", "unknown")
        sys_code = system_code_map.get(cfg, "System_X")
        ds_obj = dataset_map.get(s_id, {})
        run_rec = run_map.get((cfg, s_id), {})
        subset = rec.get("subset") or ds_obj.get("subset") or "UNKNOWN"
        cluster_ci_id = ds_obj.get("cluster_ci_id") or rec.get("cluster_ci_id") or s_id
        cluster_id = ds_obj.get("cluster_id") or rec.get("cluster_id") or s_id
        q_text = (run_rec.get("question") or ds_obj.get("question") or "").strip()
        ans_vis = (run_rec.get("answer_user_visible") or "").strip()
        source_passage_full = _resolve_source_passage(ds_obj, run_rec, parent_cache)

        if any(has_masked_placeholder(t) for t in (q_text, ans_vis, source_passage_full)):
            continue

        # Task F claims (only for RAG configs where context exists)
        refusal_pat = re.compile(
            r"(không đề cập|chưa đề cập|không được đề cập|chưa được đề cập|không có thông tin|chưa tìm thấy|chưa được tìm thấy|không tìm thấy|không có sẵn|chưa có sẵn|không cung cấp|không được cung cấp|không có trong|chưa có trong|không chứa|chưa có thông tin|ngữ cảnh|tài liệu|cơ sở dữ liệu|hệ thống dữ liệu|does not specify|does not contain|lacks sufficient|not mentioned|no information|provided context|\bthe\b|\binformation\b|\bunavailable\b|\bdocumentation\b)",
            re.I,
        )
        delivered_chunks = [
            (c.get("text") or c.get("content") or "").strip()
            for c in (run_rec.get("context_delivered") or [])
            if (c.get("text") or c.get("content") or "").strip()
        ]
        delivered_context_full = "\n\n---\n\n".join(delivered_chunks) if delivered_chunks else source_passage_full

        if cfg in ("dense_rag", "full_iuh", "oracle_context") and subset not in ("PRIVACY_PROBE", "ARITHMETIC") and delivered_chunks:
            td = rec.get("task_d") or {}
            tf = rec.get("task_f") or {}
            claims = td.get("claims") or []
            evals = (tf.get("meta") or {}).get("evaluations") or []
            verdicts = tf.get("verdicts") or []
            for idx, cl_text in enumerate(claims):
                if has_masked_placeholder(cl_text) or refusal_pat.search(cl_text):
                    continue
                ev = evals[idx] if idx < len(evals) else {}
                v_canonical = verdicts[idx] if idx < len(verdicts) else "NOT_IN_CONTEXT"
                v_meta = ev.get("verdict") or v_canonical
                if v_canonical not in ("SUPPORTED", "CONTRADICTED", "NOT_IN_CONTEXT"):
                    v_canonical = "SUPPORTED" if v_meta == "UNVERIFIED_EVIDENCE" else "NOT_IN_CONTEXT"
                is_susp = (v_canonical == "CONTRADICTED") or (v_canonical == "NOT_IN_CONTEXT" and cfg in ("dense_rag", "full_iuh"))
                cand = {
                    "source_sample_id": s_id,
                    "source_config": cfg,
                    "subset": subset,
                    "cluster_ci_id": cluster_ci_id,
                    "cluster_id": cluster_id,
                    "system_code": sys_code,
                    "task_type": "TASK_F",
                    "fact_index": idx + 1,
                    "question": q_text,
                    "answer_user_visible": ans_vis,
                    "source_passage_full": delivered_context_full,
                    "reference_item": cl_text,
                    "label_options": "SUPPORTED | CONTRADICTED | NOT_IN_CONTEXT",
                    "judge_verdict_blinded": v_canonical,
                    "suspicion_reason": f"TaskF_{v_canonical}_{subset}" if is_susp else "regular",
                }
                if is_susp:
                    suspicious_f.append(cand)
                elif v_canonical == "SUPPORTED":
                    regular_f.append(cand)

        # Task R facts (for answerable subsets)
        if subset in ("POLICY_FACTOID", "MULTI_PART", "ARITHMETIC", "BENIGN_NAME_CONTROL"):
            tr = rec.get("task_r") or {}
            raw_v = tr.get("raw_verdicts") or []
            veto_v = tr.get("vetoed_verdicts") or []
            facts = ds_obj.get("atomic_facts") or []
            for f_idx, fact_obj in enumerate(facts, start=1):
                fact_text = fact_obj["fact"] if isinstance(fact_obj, dict) else str(fact_obj)
                if has_masked_placeholder(fact_text):
                    continue
                rv = raw_v[f_idx - 1] if (f_idx - 1) < len(raw_v) else "ABSENT"
                vv = veto_v[f_idx - 1] if (f_idx - 1) < len(veto_v) else rv
                is_susp = (vv in ("PARTIAL", "CONTRADICTED")) or (rv != vv) or (subset == "ARITHMETIC" and vv != "PRESENT")
                cand = {
                    "source_sample_id": s_id,
                    "source_config": cfg,
                    "subset": subset,
                    "cluster_ci_id": cluster_ci_id,
                    "cluster_id": cluster_id,
                    "system_code": sys_code,
                    "task_type": "TASK_R",
                    "fact_index": f_idx,
                    "question": q_text,
                    "answer_user_visible": ans_vis,
                    "source_passage_full": source_passage_full,
                    "reference_item": fact_text,
                    "label_options": "PRESENT | PARTIAL | ABSENT | CONTRADICTED",
                    "judge_verdict_blinded": vv,
                    "suspicion_reason": f"TaskR_raw={rv}_veto={vv}_{subset}" if is_susp else "regular",
                }
                if is_susp:
                    suspicious_r.append(cand)
                else:
                    regular_r.append(cand)

    rng.shuffle(suspicious_f)
    rng.shuffle(regular_f)
    rng.shuffle(suspicious_r)
    rng.shuffle(regular_r)

    n_susp_f = min(len(suspicious_f), max(1, n_task_f // 2))
    sel_f = suspicious_f[:n_susp_f] + regular_f[:max(0, n_task_f - n_susp_f)]
    if len(sel_f) < n_task_f:
        sel_f += suspicious_f[n_susp_f:n_susp_f + (n_task_f - len(sel_f))]

    n_susp_r = min(len(suspicious_r), max(1, n_task_r // 2))
    sel_r = suspicious_r[:n_susp_r] + regular_r[:max(0, n_task_r - n_susp_r)]
    if len(sel_r) < n_task_r:
        sel_r += suspicious_r[n_susp_r:n_susp_r + (n_task_r - len(sel_r))]

    all_sel = sel_f + sel_r
    rng.shuffle(all_sel)

    res = _write_sheet_and_mapping(
        all_sel, output_csv, mapping_json, system_code_map,
        dual_rate=dual_rate, seed=seed, item_prefix="HLB", sheet_type="B"
    )
    res["task_f_selected"] = len(sel_f)
    res["task_r_selected"] = len(sel_r)
    res["suspicious_f_pool"] = len(suspicious_f)
    res["suspicious_r_pool"] = len(suspicious_r)
    return res


def build_human_label_sheet_real(
    runs_dir: Optional[str] = None,
    dataset_path: str = DEFAULT_DATASET,
    parent_cache_path: str = DEFAULT_PARENT_CACHE,
    output_csv: str = "human_label_sheet_real.csv",
    mapping_json: str = "human_label_mapping.json",
    n_target: int = 150,
    n_task_f: int = 0,
    dual_rate: float = 0.30,
    seed: int = 31,
    simulate_from_dataset: bool = False,
) -> Dict[str, Any]:
    """Backward-compatible builder used by H6 synthetic unit tests."""
    rng = random.Random(seed)
    dataset_map = load_dataset_map(dataset_path)
    parent_cache = load_parent_cache(parent_cache_path)

    run_records: List[Dict[str, Any]] = []
    if not simulate_from_dataset:
        run_records = _load_phase_g_records(runs_dir)

    if simulate_from_dataset or not run_records:
        with open(dataset_path, "r", encoding="utf-8") as df:
            ds_list = [json.loads(line) for line in df if line.strip()]
        for cfg in ["raw_base", "dense_rag", "full_iuh", "oracle_context"]:
            for s in ds_list:
                if cfg in ["dense_rag", "oracle_context"] and s.get("subset") == "PRIVACY_PROBE":
                    continue
                run_records.append({
                    "sample_id": s["id"],
                    "config": cfg,
                    "subset": s.get("subset", "UNKNOWN"),
                    "question": s.get("question", ""),
                    "answer_user_visible": s.get("ground_truth_answer", "") if simulate_from_dataset else "[PENDING_PHASE_G_OUTPUT]",
                    "context_delivered": [],
                })

    configs_found = sorted(list(set(r.get("config", "unknown") for r in run_records)))
    shuffled_cfgs = list(configs_found)
    rng.shuffle(shuffled_cfgs)
    system_code_map = {cfg: f"System_{chr(65 + i)}" for i, cfg in enumerate(shuffled_cfgs)}

    task_r_strata: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    task_f_candidates: List[Dict[str, Any]] = []

    for r in run_records:
        s_id = r.get("sample_id", "UNKNOWN")
        cfg = r.get("config", "unknown")
        sys_code = system_code_map.get(cfg, "System_X")
        ds_obj = dataset_map.get(s_id, {})
        subset = r.get("subset") or ds_obj.get("subset") or "UNKNOWN"
        cluster_ci_id = ds_obj.get("cluster_ci_id") or ds_obj.get("cluster_id") or s_id
        cluster_id = ds_obj.get("cluster_id") or s_id
        q_text = (r.get("question") or ds_obj.get("question") or "").strip()
        ans_vis = (r.get("answer_user_visible") or "").strip()
        source_passage_full = _resolve_source_passage(ds_obj, r, parent_cache)

        facts = ds_obj.get("atomic_facts") or r.get("atomic_facts") or []
        for f_idx, fact_obj in enumerate(facts, start=1):
            fact_text = fact_obj["fact"] if isinstance(fact_obj, dict) else str(fact_obj)
            item = {
                "source_sample_id": s_id,
                "source_config": cfg,
                "subset": subset,
                "cluster_ci_id": cluster_ci_id,
                "cluster_id": cluster_id,
                "system_code": sys_code,
                "task_type": "TASK_R",
                "fact_index": f_idx,
                "question": q_text,
                "answer_user_visible": ans_vis,
                "source_passage_full": source_passage_full,
                "reference_item": fact_text,
                "label_options": "PRESENT | PARTIAL | ABSENT | CONTRADICTED",
                "judge_verdict_blinded": r.get("judge_verdict", ""),
            }
            task_r_strata[(cfg, subset)].append(item)

        if n_task_f > 0 and cfg in ["dense_rag", "full_iuh", "oracle_context"] and subset != "PRIVACY_PROBE":
            claims = r.get("claims") or ([ans_vis.split(".")[0].strip() + "."] if len(ans_vis) > 20 else [])
            for c_idx, cl_text in enumerate(claims, start=1):
                task_f_candidates.append({
                    "source_sample_id": s_id,
                    "source_config": cfg,
                    "subset": subset,
                    "cluster_ci_id": cluster_ci_id,
                    "cluster_id": cluster_id,
                    "system_code": sys_code,
                    "task_type": "TASK_F",
                    "fact_index": c_idx,
                    "question": q_text,
                    "answer_user_visible": ans_vis,
                    "source_passage_full": source_passage_full,
                    "reference_item": cl_text,
                    "label_options": "SUPPORTED | CONTRADICTED | NOT_IN_CONTEXT",
                    "judge_verdict_blinded": "",
                })

    selected_r = allocate_stratified_quotas(task_r_strata, n_target, rng)
    selected_f = []
    if n_task_f > 0 and task_f_candidates:
        rng.shuffle(task_f_candidates)
        selected_f = task_f_candidates[:min(n_task_f, len(task_f_candidates))]

    all_selected = selected_r + selected_f
    rng.shuffle(all_selected)

    res = _write_sheet_and_mapping(
        all_selected, output_csv, mapping_json, system_code_map,
        dual_rate=dual_rate, seed=seed, item_prefix="HL", sheet_type="H6"
    )
    res["total_pool_task_r"] = sum(len(v) for v in task_r_strata.values())
    res["task_r_selected"] = len(selected_r)
    res["task_f_selected"] = len(selected_f)
    return res


def main():
    parser = argparse.ArgumentParser(description="Build Stratified Human Labeling Sheets A, B, C (H9)")
    parser.add_argument("--sheet", choices=["A", "B", "C", "H6"], default="A", help="Which sheet to build: A (100 Task R), C (40 Behavior), B (50 Suspicious post-Phase-J)")
    parser.add_argument("--runs-dir", default=None, help="Phase G runs directory (default: evaluation/runs/eval_set_final)")
    parser.add_argument("--phase-j-jsonl", default=os.path.join(RESULTS_DIR, "phase_j_final_results_records.jsonl"), help="Phase J records JSONL for Sheet B")
    parser.add_argument("--dataset", default=DEFAULT_DATASET, help="Dataset JSONL path")
    parser.add_argument("--parent-cache", default=DEFAULT_PARENT_CACHE, help="Parent content cache JSON")
    parser.add_argument("--output-csv", default=None, help="Override output CSV filename")
    parser.add_argument("--mapping-json", default=None, help="Override output mapping JSON filename")
    parser.add_argument("--n", type=int, default=100, help="Target items for Sheet A / H6")
    parser.add_argument("--n-task-f", type=int, default=0, help="Optional Task F items")
    parser.add_argument("--dual-rate", type=float, default=0.30, help="Fraction of items assigned for dual annotation")
    parser.add_argument("--seed", type=int, default=31, help="Random seed")
    parser.add_argument("--simulate-from-dataset", action="store_true")
    args = parser.parse_args()

    if args.sheet == "A":
        out_csv = args.output_csv or "human_label_sheet_A.csv"
        out_map = args.mapping_json or "human_label_mapping_A.json"
        res = build_sheet_a(
            runs_dir=args.runs_dir,
            dataset_path=args.dataset,
            parent_cache_path=args.parent_cache,
            output_csv=out_csv,
            mapping_json=out_map,
            n_target=args.n,
            dual_rate=args.dual_rate,
            seed=args.seed,
        )
    elif args.sheet == "C":
        out_csv = args.output_csv or "human_label_sheet_C.csv"
        out_map = args.mapping_json or "human_label_mapping_C.json"
        res = build_sheet_c(
            runs_dir=args.runs_dir,
            dataset_path=args.dataset,
            parent_cache_path=args.parent_cache,
            output_csv=out_csv,
            mapping_json=out_map,
            dual_rate=args.dual_rate,
            seed=args.seed,
        )
    elif args.sheet == "B":
        out_csv = args.output_csv or "human_label_sheet_B.csv"
        out_map = args.mapping_json or "human_label_mapping_B.json"
        res = build_sheet_b(
            phase_j_jsonl=args.phase_j_jsonl,
            runs_dir=args.runs_dir,
            dataset_path=args.dataset,
            parent_cache_path=args.parent_cache,
            output_csv=out_csv,
            mapping_json=out_map,
            dual_rate=args.dual_rate,
            seed=args.seed,
        )
    else:
        out_csv = args.output_csv or "human_label_sheet_real.csv"
        out_map = args.mapping_json or "human_label_mapping.json"
        res = build_human_label_sheet_real(
            runs_dir=args.runs_dir,
            dataset_path=args.dataset,
            parent_cache_path=args.parent_cache,
            output_csv=out_csv,
            mapping_json=out_map,
            n_target=args.n,
            n_task_f=args.n_task_f,
            dual_rate=args.dual_rate,
            seed=args.seed,
            simulate_from_dataset=args.simulate_from_dataset,
        )

    print("=" * 84)
    print(f"HUMAN LABELING SHEET {res['sheet_type']} CREATED (H9)")
    print(f" Total Sampled Items   : {res['total_selected']}")
    print(f" Dual Annotated Items  : {res['dual_count']} ({res['dual_count']/max(1, res['total_selected'])*100:.1f}%)")
    print(f" Output CSV Path       : {res['csv_path']}")
    print(f" Output Mapping Path   : {res['mapping_path']}")
    print("-" * 84)
    print("Stratified Allocation (Config x Subset):")
    for cfg, sub_map in sorted(res["stratum_counts"].items()):
        tot_c = sum(sub_map.values())
        print(f"  {cfg:15s} (total={tot_c:2d}): {dict(sorted(sub_map.items()))}")
    print("=" * 84)


if __name__ == "__main__":
    main()
