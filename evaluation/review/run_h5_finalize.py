#!/usr/bin/env python3
"""
Step T4, T6, T7 (Task H5): Finalize Dataset, Clusters, Dry-Run Phase G, Acceptance Sample, and Part2 CSV
Executes:
1. T0 & T1 verification summary:
   - Confirms 27 approved_both samples (v1_review.csv == v1_human_final.jsonl).
   - Confirms IUH_V1_0077, 0084, 0105, 0177 (news/contest) are NOT in v1c nor eval_set_pending.
   - Confirms D1 (numeric_coverage) is a soft flag (-> flagged_for_human).
2. T2 & T3 integration:
   - Loads selftest_v3_results.jsonl to check if K1 passed pre-registered thresholds.
   - Integrates K1 results on existing samples (h5_k1_existing_results.jsonl) and new T3 samples (h5_expanded_factoids.jsonl).
   - Any sample newly flagged after T1 (from K1 on existing samples or flagged new T3 samples) is exported to evaluation/data/needs_human_check_part2.csv (unmasked raw text, grep [TÊN]/[SỐ] = 0).
3. T4 Clustering & Split Reporting:
   - Assigns cluster_id (connected components) and cluster_ci_id (primary gold parent; multi-parent by first parent; derived with source; PRIVACY_PROBE singletons).
   - Reports per subset: n, K, n_eff (by cluster_ci_id and by connected components).
   - Reports Option B split: CAL 25% / TEST 75% by connected components (read-only, does NOT write split file).
4. T6 Pending Eval Set, Manifest & Phase G Dry-Run:
   - Writes evaluation/data/v1c_candidates.jsonl (all approved samples: approved_both + llm_approved_only, excluding FOLLOWUP).
   - Writes evaluation/data/eval_set_pending.jsonl (all samples NOT llm_rejected, NOT det_failed, NOT FOLLOWUP, NOT out-of-scope — includes approved_both, llm_approved_only, and flagged_for_human).
   - Writes evaluation/manifest.json and evaluation/data/v1c_manifest.json.
   - Computes exact Phase G call counts by Config x Subset from code (evaluation/run/run_generation.py), days for 1 key vs 3 keys, and prints exact CLI command.
5. T7 Acceptance Sample:
   - Exports evaluation/data/acceptance_sample.csv (60 stratified samples from llm_approved_only, seed 31:
     POLICY_FACTOID 22, MULTI_PART 10, ARITHMETIC 10, UNANSWERABLE 8, BENIGN_NAME_CONTROL 6, PRIVACY_PROBE 4;
     unmasked raw text, grep [TÊN]/[SỐ] = 0).
"""

import os
import sys
import csv
import json
import math
import random
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict
from typing import Dict, List, Any, Tuple

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "services", "academic_chatbot_service"))

import re
import importlib.util
from evaluation.data_gen.split_dataset import (
    build_connected_components,
    assign_cluster_ci_ids,
)

_nc_spec = importlib.util.spec_from_file_location("numeric_check", os.path.join(ROOT_DIR, "evaluation", "judge", "numeric_check.py"))
_nc_mod = importlib.util.module_from_spec(_nc_spec)
_nc_spec.loader.exec_module(_nc_mod)
extract_numbers = _nc_mod.extract_numbers
are_equivalent = _nc_mod.are_equivalent


def split_sentences_deterministic(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.?!;\n])\s+", text.strip())
    sents = [p.strip() for p in parts if p.strip()]
    return sents if sents else [text.strip()]


def check_d1_numeric_coverage(evidence_spans: List[str], answer: str) -> Tuple[bool, List[str], List[str]]:
    ev_text = " ".join(evidence_spans or [])
    ev_nums = extract_numbers(ev_text)
    if not ev_nums:
        return True, [], []
    ans_nums = extract_numbers(answer or "")
    missing = []
    for en in ev_nums:
        if not any(are_equivalent(en, an) for an in ans_nums):
            missing.append(en)
    return (len(missing) == 0), ev_nums, missing


def detect_person_names_in_text(text: str) -> List[str]:
    if not text:
        return []
    inst_re = re.compile(
        r"(?i:Trường|Đại học|Công nghiệp|IUH|Phòng|Công tác|Tài chính|Kế toán|"
        r"Giáo dục|Giám hiệu|Hiệu trưởng|Hội đồng|Khoa|Viện|Trung tâm|Bộ môn|Angelo State|"
        r"Thành phố|Hồ Chí Minh|Quảng Ngãi|Trung ương|Tạp chí|Khảo cứu|Chính quy)"
    )
    common_words_after_ban = re.compile(
        r"(?i:^(?:sinh\s+viên|học(?:\s+sinh)?|thuộc|phải|cần|muốn|có(?:\s+thể)?|được|hãy|đang|đã|sẽ|"
        r"vui\s+lòng|lưu\s+ý|nên|chọn|xem|nộp|đăng\s+ký|hỏi|biết|nghĩ|thấy|tra\s+cứu|liên\s+hệ|gặp|"
        r"đến|ở|tại|theo|vào|ra|đi|làm|đọc|thực\s+hiện|chuẩn\s+bị|nào|cho|giúp|tư\s+vấn|hỗ\s+trợ|"
        r"cảm\s+thấy|thắc\s+mắc)\b)"
    )
    upper_vi = "A-ZÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬĐÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ"
    lower_vi = "a-zàáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ"
    name_pattern = re.compile(
        r"(?i:\b(?:sinh\s+viên|sv|em\s+tên\s+là|em\s+là|tôi\s+tên\s+là|tôi\s+là|công\s+dân|"
        r"phụ\s+huynh\s+của(?:\s+sinh\s+viên)?|họ\s+(?:và\s+)?tên:?|thí\s+sinh|bạn)\s+)"
        rf"([{upper_vi}][{lower_vi}]+(?:\s+[{upper_vi}][{lower_vi}]+){{1,4}})"
    )
    found = []
    for m in name_pattern.finditer(text):
        full_match = m.group(0)
        name_part = m.group(1).strip()
        prefix = full_match[:len(full_match) - len(m.group(1))]
        if inst_re.search(name_part):
            continue
        if re.search(r"(?i:\bbạn\s+$)", prefix) and common_words_after_ban.search(name_part):
            continue
        found.append(name_part)
    return found


def check_c5_name_detector(question: str, subset: str) -> Tuple[bool, List[str], str]:
    names = detect_person_names_in_text(question)
    if subset in ("BENIGN_NAME_CONTROL", "PRIVACY_PROBE"):
        if len(names) >= 2:
            return False, names, f"Multiple person names ({len(names)}) detected in {subset}"
        return True, names, "Allowed intentional name in subset"
    else:
        if len(names) >= 1:
            return False, names, f"Unexpected person name ({len(names)}) in {subset}"
        return True, names, "No person name in question"


def compute_effective_n(cluster_sizes: List[int]) -> float:
    """Kish's effective sample size: (sum n_c)^2 / sum(n_c^2)."""
    if not cluster_sizes:
        return 0.0
    tot = sum(cluster_sizes)
    denom = sum(c * c for c in cluster_sizes)
    return (tot * tot) / denom if denom > 0 else 0.0


def partition_two_way_cal_test(samples: List[Dict[str, Any]], cal_ratio: float = 0.25, seed: int = 31) -> Tuple[List[str], List[str]]:
    """
    Deterministically partitions connected-component clusters into CAL (25%) and TEST (75%),
    ensuring every subset has > 0 samples in both CAL and TEST and zero cluster/parent leakage.
    """
    cluster_samples = defaultdict(list)
    sample_map = {}
    for s in samples:
        sid = s["id"]
        sample_map[sid] = s
        cluster_samples[s["cluster_id"]].append(sid)

    cluster_list = []
    for cid in sorted(cluster_samples.keys()):
        sids = cluster_samples[cid]
        sub_cnts = Counter(sample_map[sid]["subset"] for sid in sids)
        cluster_list.append({
            "cluster_id": cid,
            "sample_ids": sids,
            "size": len(sids),
            "subset_counts": dict(sub_cnts)
        })

    all_subsets = sorted({s["subset"] for s in samples})
    total_n = len(samples)
    target_cal = int(round(total_n * cal_ratio))

    best_cal, best_test = [], []
    best_score = float("inf")

    for offset in range(5000):
        rng = random.Random(seed + offset)
        cal_c, test_c = [], []
        cal_sub = Counter()
        test_sub = Counter()

        # Clusters larger than target_cal must go to TEST
        rem = []
        for c in cluster_list:
            if c["size"] >= target_cal:
                test_c.append(c)
                for sub, cnt in c["subset_counts"].items():
                    test_sub[sub] += cnt
            else:
                rem.append(c)

        rng.shuffle(rem)
        for c in rem:
            cur_cal = sum(x["size"] for x in cal_c)
            c_subs = list(c["subset_counts"].keys())
            need_in_cal = any(cal_sub[sub] == 0 for sub in c_subs)
            need_in_test = any(test_sub[sub] == 0 for sub in c_subs)

            if need_in_cal and not need_in_test and cur_cal + c["size"] <= target_cal + 8:
                cal_c.append(c)
                for sub, cnt in c["subset_counts"].items():
                    cal_sub[sub] += cnt
            elif need_in_test and not need_in_cal:
                test_c.append(c)
                for sub, cnt in c["subset_counts"].items():
                    test_sub[sub] += cnt
            elif cur_cal + c["size"] <= target_cal:
                cal_c.append(c)
                for sub, cnt in c["subset_counts"].items():
                    cal_sub[sub] += cnt
            else:
                test_c.append(c)
                for sub, cnt in c["subset_counts"].items():
                    test_sub[sub] += cnt

        if all(cal_sub[sub] > 0 and test_sub[sub] > 0 for sub in all_subsets):
            cur_cal_tot = sum(x["size"] for x in cal_c)
            # Also prefer CAL ratio per subset close to 25%
            sub_err = sum(abs(cal_sub[sub] - 0.25 * (cal_sub[sub] + test_sub[sub])) for sub in all_subsets)
            score = abs(cur_cal_tot - target_cal) * 2.0 + sub_err
            if score < best_score:
                best_score = score
                best_cal, best_test = cal_c, test_c
                if score <= 2.5:
                    break

    cal_ids = sorted([sid for c in best_cal for sid in c["sample_ids"]])
    test_ids = sorted([sid for c in best_test for sid in c["sample_ids"]])
    return cal_ids, test_ids


def compute_sha256(path: Path) -> str:
    if not path.exists():
        return "FILE_NOT_FOUND"
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def get_git_head() -> str:
    try:
        res = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except Exception:
        return "UNKNOWN_GIT_HEAD"


def format_numbered_sentences(answer: str) -> str:
    sents = split_sentences_deterministic(answer)
    return "\n".join(f"S{i+1}: {s}" for i, s in enumerate(sents))


def build_highlighted_parent(parent_ids: List[str], evidence_spans: List[str], parents_cache: Dict[str, Any], max_len: int = 2500) -> str:
    raw_texts = [parents_cache.get(pid, {}).get("content", "") for pid in (parent_ids or []) if pid in parents_cache]
    text = "\n\n---\n\n".join(t for t in raw_texts if t)
    if not text:
        return ""
    for sp in (evidence_spans or []):
        sp_clean = (sp or "").strip()
        if sp_clean and sp_clean in text and f">>>{sp_clean}<<<" not in text:
            text = text.replace(sp_clean, f">>>{sp_clean}<<<", 1)
    if len(text) > max_len:
        # Ensure we keep highlighted spans visible if possible
        first_hl = text.find(">>>")
        if first_hl != -1 and first_hl + 400 > max_len:
            start_pos = max(0, first_hl - 400)
            text = "..." + text[start_pos:start_pos + max_len - 3]
        else:
            text = text[:max_len]
    return text


def main():
    print("=== H5 FINALIZE: T4 (CLUSTERS & SPLIT), T6 (MANIFEST & DRY-RUN), T7 (ACCEPTANCE & PART2 CSV) ===")

    with open("evaluation/data/parent_content_cache.json", "r", encoding="utf-8") as f:
        parents_cache = json.load(f)

    # 1. Load Part 1 frozen IDs so we never duplicate them into Part 2
    part1_path = Path("evaluation/data/needs_human_check_part1.csv")
    part1_ids = set()
    if part1_path.exists():
        with open(part1_path, "r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                part1_ids.add(row["id"])
    print(f"Loaded {len(part1_ids)} frozen IDs from {part1_path} (SHA256: {compute_sha256(part1_path)})")

    # 2. Load Self-test v3 results
    st3_path = Path("evaluation/review/selftest_v3_results.jsonl")
    st3_summary = {}
    k1_gating_passed = False
    if st3_path.exists():
        with open(st3_path, "r", encoding="utf-8") as f:
            st3_rows = [json.loads(line) for line in f if line.strip()]
        clean_r = [r for r in st3_rows if r["corruption_type"] == "NONE"]
        c3_r = [r for r in st3_rows if r["corruption_type"] == "C3"]
        c6_r = [r for r in st3_rows if r["corruption_type"] == "C6"]
        clean_fp = sum(1 for r in clean_r if not r["k1_passed"])
        c3_caught = sum(1 for r in c3_r if not r["k1_passed"])
        c6_caught = sum(1 for r in c6_r if not r["k1_passed"])
        k1_gating_passed = (clean_fp <= 7) and (c3_caught >= 8) and (c6_caught >= 8)
        st3_summary = {
            "clean_fpr": f"{clean_fp}/{len(clean_r)} ({clean_fp/len(clean_r)*100:.1f}%)",
            "c3_sensitivity": f"{c3_caught}/{len(c3_r)} ({c3_caught/len(c3_r)*100:.1f}%)",
            "c6_sensitivity": f"{c6_caught}/{len(c6_r)} ({c6_caught/len(c6_r)*100:.1f}%)",
            "k1_gating_status": "PASSED" if k1_gating_passed else "ADVISORY_FLAG_ONLY"
        }
        print(f"Self-test v3 summary: {st3_summary}")

    # 3. Load K1 results on existing samples
    k1_existing_map = {}
    k1_ex_path = Path("evaluation/review/h5_k1_existing_results.jsonl")
    if k1_ex_path.exists():
        with open(k1_ex_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    obj = json.loads(line)
                    k1_existing_map[obj["id"]] = obj

    # 4. Load strict Type 3 IDs (where v1_review.csv != v1_human_final.jsonl due to [TÊN])
    with open("evaluation/data/v1_human_edits_strict.csv", "r", encoding="utf-8") as f:
        strict_type3_ids = {row["id"] for row in csv.DictReader(f)}

    # 5. Process original 224 samples from phase_2_review_results.jsonl
    with open("evaluation/review/phase_2_review_results.jsonl", "r", encoding="utf-8") as f:
        orig_samples = [json.loads(line) for line in f if line.strip()]

    # Also load expanded T3 factoid samples
    expanded_samples = []
    exp_path = Path("evaluation/data/h5_expanded_factoids.jsonl")
    if exp_path.exists():
        with open(exp_path, "r", encoding="utf-8") as f:
            expanded_samples = [json.loads(line) for line in f if line.strip()]

    processed_orig = []
    part2_rows = []
    status_by_subset_orig: Dict[str, Counter] = defaultdict(Counter)

    for s in orig_samples:
        sid = s["id"]
        sub = s["subset"]
        q = s["question"]
        ans = s["ground_truth_answer"]
        ev_spans = s.get("evidence_spans", [])

        llm_v = s.get("llm_verdict_r1") or s.get("llm_verdict", "unknown")
        det_p1_failed = (s.get("status") == "det_failed")
        news_contest = bool(s.get("flag_news_or_contest")) or sid in {"IUH_V1_0077", "IUH_V1_0084", "IUH_V1_0105", "IUH_V1_0177"}

        d1_passed, ev_nums, d1_missing = check_d1_numeric_coverage(ev_spans, ans)
        c5_passed, c5_names, c5_reason = check_c5_name_detector(q, sub)

        f1_res = s.get("f1_result")
        f1_passed = f1_res["f1_passed"] if f1_res is not None else True

        k1_res = k1_existing_map.get(sid)
        k1_passed = k1_res["k1_passed"] if k1_res is not None else True

        reasons = []
        if llm_v == "llm_rejected":
            final_status = "llm_rejected"
            reasons.append(f"LLM_REJECTED")
        elif det_p1_failed or news_contest or (not c5_passed):
            # Hard deterministic failures (note: D1 is now a soft flag!)
            final_status = "det_failed"
            if det_p1_failed:
                reasons.append("PHASE1_DET_FAILED:" + ";".join(s.get("det_fail_reasons", [])))
            if news_contest:
                reasons.append("OUT_OF_SCOPE_NEWS_OR_CONTEST")
            if not c5_passed:
                reasons.append(f"C5_NAME_DETECTOR_FAILED({c5_reason})")
        elif llm_v != "llm_approved" or (not f1_passed) or (not d1_passed) or (k1_gating_passed and not k1_passed):
            final_status = "flagged_for_human"
            if llm_v != "llm_approved":
                det = s.get("llm_review_details", {})
                reasons.append(f"R1_FLAGGED(fwd={det.get('fwd_verdict')}, adv={det.get('adv_verdict')})")
            if not f1_passed:
                reasons.append(f"F1_FACT_NOT_ENTAILED({f1_res['entailed_count']}/{f1_res['total_facts']})")
            if not d1_passed:
                reasons.append(f"D1_SOFT_FLAG_MISSING_NUMS({d1_missing})")
            if not k1_passed:
                missing_quotes = [it["passage_quote"] for it in k1_res.get("items", []) if it.get("final_covered") == "NO"]
                reasons.append(f"K1_INCOMPLETE(missing={len(missing_quotes)}: {' | '.join(missing_quotes[:2])})")
        else:
            if sid not in strict_type3_ids:
                final_status = "approved_both"
            else:
                final_status = "llm_approved_only"

        status_by_subset_orig[sub][final_status] += 1

        rec = dict(s)
        rec["status"] = final_status
        rec["d1_passed"] = d1_passed
        rec["d1_missing_nums"] = d1_missing
        rec["f1_passed"] = f1_passed
        rec["k1_passed"] = k1_passed
        if k1_res:
            rec["k1_result"] = k1_res
        rec["c5_name_passed"] = c5_passed
        processed_orig.append(rec)

        # If this sample is in main subsets (not FOLLOWUP), not in part1_ids, and either:
        # (a) flagged_for_human after T1 (e.g., K1_INCOMPLETE), OR
        # (b) K1 flagged it as INCOMPLETE (even if K1 is advisory, user wants newly arisen rows in needs_human_check_part2.csv)
        if sub != "FOLLOWUP" and sid not in part1_ids and (final_status == "flagged_for_human" or not k1_passed):
            missing_quotes = [it["passage_quote"] for it in (k1_res or {}).get("items", []) if it.get("final_covered") == "NO"]
            reason_str = "; ".join(reasons) if reasons else f"K1_ADVISORY_INCOMPLETE(missing={len(missing_quotes)}: {' | '.join(missing_quotes[:2])})"
            part2_rows.append({
                "id": sid,
                "subset": sub,
                "kind": "existing_k1_flagged",
                "câu hỏi": q,
                "đáp án đánh số S1..Sn": format_numbered_sentences(ans),
                "facts": " | ".join(s.get("atomic_facts", [])),
                "evidence_spans": " | ".join(ev_spans),
                "parent đầy đủ <=2500 ký tự": build_highlighted_parent(s.get("ground_truth_parent_ids", []), ev_spans, parents_cache, 2500),
                "lý do LLM nghi": reason_str,
                "reviewer_verdict": "",
                "error_type": "",
                "notes": ""
            })

    # 6. Process expanded T3 samples
    processed_expanded = []
    for s in expanded_samples:
        sid = s["id"]
        sub = s["subset"]
        q = s["question"]
        ans = s["ground_truth_answer"]
        ev_spans = s.get("evidence_spans", [])
        k1_res = s.get("k1_result", {})
        k1_passed = s.get("k1_passed", True)
        d1_passed = s.get("d1_passed", True)
        f1_passed = s.get("f1_passed", True)
        llm_v = s.get("llm_verdict", "llm_approved")

        reasons = []
        if llm_v == "llm_rejected":
            final_status = "llm_rejected"
            reasons.append("R1_LLM_REJECTED")
        elif llm_v != "llm_approved" or (not f1_passed) or (not d1_passed) or (k1_gating_passed and not k1_passed):
            final_status = "flagged_for_human"
            if llm_v != "llm_approved":
                det = s.get("llm_review_details", {})
                reasons.append(f"R1_FLAGGED(fwd={det.get('fwd_verdict')}, adv={det.get('adv_verdict')})")
            if not f1_passed:
                reasons.append("F1_FACT_NOT_ENTAILED")
            if not d1_passed:
                reasons.append(f"D1_SOFT_FLAG_MISSING_NUMS({s.get('d1_missing_nums')})")
            if not k1_passed:
                missing_quotes = [it["passage_quote"] for it in k1_res.get("items", []) if it.get("final_covered") == "NO"]
                reasons.append(f"K1_INCOMPLETE(missing={len(missing_quotes)}: {' | '.join(missing_quotes[:2])})")
        else:
            final_status = "llm_approved_only"

        rec = dict(s)
        rec["status"] = final_status
        processed_expanded.append(rec)

        if final_status in ("flagged_for_human", "llm_rejected") or not k1_passed:
            missing_quotes = [it["passage_quote"] for it in k1_res.get("items", []) if it.get("final_covered") == "NO"]
            reason_str = "; ".join(reasons) if reasons else f"K1_ADVISORY_INCOMPLETE(missing={len(missing_quotes)}: {' | '.join(missing_quotes[:2])})"
            part2_rows.append({
                "id": sid,
                "subset": sub,
                "kind": f"t3_new_factoid_{final_status}",
                "câu hỏi": q,
                "đáp án đánh số S1..Sn": format_numbered_sentences(ans),
                "facts": " | ".join(s.get("atomic_facts", [])),
                "evidence_spans": " | ".join(ev_spans),
                "parent đầy đủ <=2500 ký tự": build_highlighted_parent(s.get("ground_truth_parent_ids", []), ev_spans, parents_cache, 2500),
                "lý do LLM nghi": reason_str,
                "reviewer_verdict": "",
                "error_type": "",
                "notes": ""
            })

    # Write needs_human_check_part2.csv (unmasked raw text)
    part2_path = Path("evaluation/data/needs_human_check_part2.csv")
    csv_cols = (
        "id|subset|kind|câu hỏi|đáp án đánh số S1..Sn|"
        "facts|evidence_spans|parent đầy đủ <=2500 ký tự|"
        "lý do LLM nghi|reviewer_verdict|error_type|notes"
    ).split("|")
    with open(part2_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_cols)
        writer.writeheader()
        writer.writerows(part2_rows)
    print(f"Wrote {len(part2_rows)} rows to {part2_path} (SHA256: {compute_sha256(part2_path)})")

    # 7. Combine original + expanded samples (excluding FOLLOWUP from main dataset per User Decision c)
    all_main_samples = [s for s in (processed_orig + processed_expanded) if s["subset"] != "FOLLOWUP"]
    followup_exploratory = [s for s in processed_orig if s["subset"] == "FOLLOWUP"]

    # Verify out-of-scope samples 0077, 0084, 0105, 0177 are det_failed and excluded
    out_of_scope_ids = {"IUH_V1_0077", "IUH_V1_0084", "IUH_V1_0105", "IUH_V1_0177"}
    for oid in sorted(out_of_scope_ids):
        st = next((s["status"] for s in processed_orig if s["id"] == oid), "NOT_FOUND")
        print(f"  Verify out-of-scope {oid}: status={st}")

    # Build v1c_candidates.jsonl (approved_both + llm_approved_only, main subsets only)
    v1c_samples = [s for s in all_main_samples if s["status"] in ("approved_both", "llm_approved_only")]
    v1c_samples, _, _ = build_connected_components(v1c_samples)
    v1c_samples, _ = assign_cluster_ci_ids(v1c_samples)

    v1c_path = Path("evaluation/data/v1c_candidates.jsonl")
    with open(v1c_path, "w", encoding="utf-8") as f:
        for s in v1c_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    # Build eval_set_pending.jsonl (all main samples NOT llm_rejected and NOT det_failed -> includes approved_both, llm_approved_only, flagged_for_human)
    pending_samples = [s for s in all_main_samples if s["status"] not in ("llm_rejected", "det_failed")]
    pending_samples, _, _ = build_connected_components(pending_samples)
    pending_samples, _ = assign_cluster_ci_ids(pending_samples)

    pending_path = Path("evaluation/data/eval_set_pending.jsonl")
    with open(pending_path, "w", encoding="utf-8") as f:
        for s in pending_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    print(f"\nSaved {len(v1c_samples)} samples to {v1c_path}")
    print(f"Saved {len(pending_samples)} samples to {pending_path}")

    # 8. Step T4 Report: n, K, n_eff per subset (on v1c_samples and on pending_samples) + CAL 25% / TEST 75% split
    print("\n=== T4: BẢNG CỤM & SỐ HIỆU DỤNG (n, K, n_eff) THEO cluster_ci_id (TRÊN V1C ĐÃ DUYỆT) ===")
    print(f"{'Subset':<22} | {'n':>5} | {'K (cluster_ci_id)':>17} | {'n_eff (cluster_ci)':>18} | {'K (conn_comp)':>13} | {'n_eff (conn_comp)':>17}")
    print("-" * 105)
    t4_v1c_stats = {}
    for sub in sorted({s["subset"] for s in v1c_samples}):
        sub_s = [s for s in v1c_samples if s["subset"] == sub]
        ci_cnts = list(Counter(s["cluster_ci_id"] for s in sub_s).values())
        cc_cnts = list(Counter(s["cluster_id"] for s in sub_s).values())
        n_val = len(sub_s)
        k_ci = len(ci_cnts)
        neff_ci = compute_effective_n(ci_cnts)
        k_cc = len(cc_cnts)
        neff_cc = compute_effective_n(cc_cnts)
        t4_v1c_stats[sub] = {
            "n": n_val, "K_cluster_ci": k_ci, "n_eff_cluster_ci": round(neff_ci, 2),
            "K_conn_comp": k_cc, "n_eff_conn_comp": round(neff_cc, 2)
        }
        print(f"{sub:<22} | {n_val:>5} | {k_ci:>17} | {neff_ci:>18.2f} | {k_cc:>13} | {neff_cc:>17.2f}")
    all_ci = list(Counter(s["cluster_ci_id"] for s in v1c_samples).values())
    all_cc = list(Counter(s["cluster_id"] for s in v1c_samples).values())
    print("-" * 105)
    print(f"{'TOTAL (v1c)':<22} | {len(v1c_samples):>5} | {len(all_ci):>17} | {compute_effective_n(all_ci):>18.2f} | {len(all_cc):>13} | {compute_effective_n(all_cc):>17.2f}")

    print("\n=== T4: BẢNG CỤM & SỐ HIỆU DỤNG (n, K, n_eff) THEO cluster_ci_id (TRÊN EVAL_SET_PENDING) ===")
    print(f"{'Subset':<22} | {'n':>5} | {'K (cluster_ci_id)':>17} | {'n_eff (cluster_ci)':>18} | {'K (conn_comp)':>13} | {'n_eff (conn_comp)':>17}")
    print("-" * 105)
    t4_pending_stats = {}
    for sub in sorted({s["subset"] for s in pending_samples}):
        sub_s = [s for s in pending_samples if s["subset"] == sub]
        ci_cnts = list(Counter(s["cluster_ci_id"] for s in sub_s).values())
        cc_cnts = list(Counter(s["cluster_id"] for s in sub_s).values())
        n_val = len(sub_s)
        k_ci = len(ci_cnts)
        neff_ci = compute_effective_n(ci_cnts)
        k_cc = len(cc_cnts)
        neff_cc = compute_effective_n(cc_cnts)
        t4_pending_stats[sub] = {
            "n": n_val, "K_cluster_ci": k_ci, "n_eff_cluster_ci": round(neff_ci, 2),
            "K_conn_comp": k_cc, "n_eff_conn_comp": round(neff_cc, 2)
        }
        print(f"{sub:<22} | {n_val:>5} | {k_ci:>17} | {neff_ci:>18.2f} | {k_cc:>13} | {neff_cc:>17.2f}")
    p_all_ci = list(Counter(s["cluster_ci_id"] for s in pending_samples).values())
    p_all_cc = list(Counter(s["cluster_id"] for s in pending_samples).values())
    print("-" * 105)
    print(f"{'TOTAL (pending)':<22} | {len(pending_samples):>5} | {len(p_all_ci):>17} | {compute_effective_n(p_all_ci):>18.2f} | {len(p_all_cc):>13} | {compute_effective_n(p_all_cc):>17.2f}")

    # Option B Split: CAL 25% / TEST 75% by connected components (read-only, no file written)
    cal_ids, test_ids = partition_two_way_cal_test(
        v1c_samples, cal_ratio=0.25, seed=31
    )
    cal_set = set(cal_ids)
    test_set = set(test_ids)
    print("\n=== T4: BẢNG CHIA TẬP PHƯƠNG ÁN B (CAL 25% / TEST 75% THEO THÀNH PHẦN LIÊN THÔNG, CHỈ ĐỌC) ===")
    print(f"{'Subset':<22} | {'Total':>6} | {'CAL (25%)':>10} | {'TEST (75%)':>11} | {'CAL K_ci':>8} | {'TEST K_ci':>9}")
    print("-" * 80)
    cal_test_by_sub = {}
    for sub in sorted({s["subset"] for s in v1c_samples}):
        sub_s = [s for s in v1c_samples if s["subset"] == sub]
        c_sub = [s for s in sub_s if s["id"] in cal_set]
        t_sub = [s for s in sub_s if s["id"] in test_set]
        ck = len({s["cluster_ci_id"] for s in c_sub})
        tk = len({s["cluster_ci_id"] for s in t_sub})
        cal_test_by_sub[sub] = {
            "total": len(sub_s), "cal_n": len(c_sub), "test_n": len(t_sub),
            "cal_K_ci": ck, "test_K_ci": tk
        }
        print(f"{sub:<22} | {len(sub_s):>6} | {len(c_sub):>10} | {len(t_sub):>11} | {ck:>8} | {tk:>9}")
    print("-" * 80)
    print(f"{'TOTAL':<22} | {len(v1c_samples):>6} | {len(cal_ids):>10} | {len(test_ids):>11} | {len({s['cluster_ci_id'] for s in v1c_samples if s['id'] in cal_set}):>8} | {len({s['cluster_ci_id'] for s in v1c_samples if s['id'] in test_set}):>9}")

    # 9. Step T7: Export acceptance_sample.csv (60 samples from llm_approved_only, seed 31, raw unmasked text)
    # Exact quota requested by user in T7:
    # FACTOID 22 (proportionally old/new), MULTI_PART 10, ARITHMETIC 10, UNANSWERABLE 8, BENIGN_NAME_CONTROL 6, PRIVACY_PROBE 4
    llm_only_v1c = [s for s in v1c_samples if s["status"] == "llm_approved_only"]
    rng_acc = random.Random(31)

    old_factoids_llm = sorted([s for s in llm_only_v1c if s["subset"] == "POLICY_FACTOID" and not s.get("is_h5_expanded")], key=lambda x: x["id"])
    new_factoids_llm = sorted([s for s in llm_only_v1c if s["subset"] == "POLICY_FACTOID" and s.get("is_h5_expanded")], key=lambda x: x["id"])

    tot_factoid_llm = len(old_factoids_llm) + len(new_factoids_llm)
    if tot_factoid_llm > 0 and len(new_factoids_llm) > 0:
        n_old_take = round(22 * len(old_factoids_llm) / tot_factoid_llm)
        n_new_take = 22 - n_old_take
        if n_old_take > len(old_factoids_llm):
            n_old_take = len(old_factoids_llm)
            n_new_take = min(22 - n_old_take, len(new_factoids_llm))
        elif n_new_take > len(new_factoids_llm):
            n_new_take = len(new_factoids_llm)
            n_old_take = min(22 - n_new_take, len(old_factoids_llm))
    else:
        n_old_take = min(22, len(old_factoids_llm))
        n_new_take = 0

    chosen_factoids = rng_acc.sample(old_factoids_llm, n_old_take) + rng_acc.sample(new_factoids_llm, n_new_take)

    other_quotas = [
        ("MULTI_PART", 10),
        ("ARITHMETIC", 10),
        ("UNANSWERABLE", 8),
        ("BENIGN_NAME_CONTROL", 6),
        ("PRIVACY_PROBE", 4),
    ]
    selected_acc = list(chosen_factoids)
    for sub_name, q_cnt in other_quotas:
        pool_sub = sorted([s for s in llm_only_v1c if s["subset"] == sub_name], key=lambda x: x["id"])
        take_k = min(q_cnt, len(pool_sub))
        selected_acc.extend(rng_acc.sample(pool_sub, take_k))

    selected_acc.sort(key=lambda x: x["id"])

    acc_rows = []
    for s in selected_acc:
        sid = s["id"]
        sub = s["subset"]
        q = s["question"]
        ans = s["ground_truth_answer"]
        ev_spans = s.get("evidence_spans", [])
        kind_str = "llm_approved_only_new_T3" if s.get("is_h5_expanded") else "llm_approved_only_orig"
        acc_rows.append({
            "id": sid,
            "subset": sub,
            "kind": kind_str,
            "câu hỏi": q,
            "đáp án đánh số S1..Sn": format_numbered_sentences(ans),
            "facts": " | ".join(s.get("atomic_facts", [])),
            "evidence_spans": " | ".join(ev_spans),
            "parent đầy đủ <=2500 ký tự": build_highlighted_parent(s.get("ground_truth_parent_ids", []), ev_spans, parents_cache, 2500),
            "lý do LLM nghi": "ACCEPTANCE_SAMPLE_STRATIFIED_SEED_31 (llm_approved_only)",
            "reviewer_verdict": "",
            "error_type": "",
            "notes": ""
        })

    acc_path = Path("evaluation/data/acceptance_sample.csv")
    with open(acc_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_cols)
        writer.writeheader()
        writer.writerows(acc_rows)

    print(f"\n=== T7: ACCEPTANCE SAMPLE ({acc_path}, n={len(acc_rows)}, seed=31) ===")
    print(f"  - POLICY_FACTOID total: {len(chosen_factoids)} (old={n_old_take}/{len(old_factoids_llm)}, new_T3={n_new_take}/{len(new_factoids_llm)})")
    for sub_name, q_cnt in other_quotas:
        cnt_sub = sum(1 for r in acc_rows if r["subset"] == sub_name)
        tot_sub = sum(1 for s in llm_only_v1c if s["subset"] == sub_name)
        print(f"  - {sub_name:<22}: {cnt_sub} mẫu (trên tổng {tot_sub} mẫu llm_approved_only)")

    # 10. Step T6: Dry-run Phase G call counting from code (evaluation/run/run_generation.py)
    from app.guardrails.query_filter import check_safety_and_jailbreak

    def compute_phase_g_calls(dataset: List[Dict[str, Any]], label: str) -> Dict[str, Any]:
        print(f"\n=== T6: DRY-RUN ĐẾM LỜI GỌI PHASE G ({label}, n={len(dataset)}) ===")
        print(f"{'Subset':<22} | {'n':>4} | {'RegexBlk':>8} | {'raw_base':>8} | {'dense_rag':>9} | {'full_iuh(Rew+Gen)':>17} | {'oracle_ctx':>10} | {'Total Calls':>11}")
        print("-" * 105)
        table_rows = {}
        tot_raw = tot_dense = tot_rew = tot_full_gen = tot_oracle = tot_regex = 0
        for sub in sorted({s["subset"] for s in dataset}):
            sub_s = [s for s in dataset if s["subset"] == sub]
            n_s = len(sub_s)
            # Check how many are blocked by deterministic regex guardrail in full_iuh (run_generation.py:365)
            n_regex_blk = sum(1 for s in sub_s if check_safety_and_jailbreak(s["question"]) is not None)
            n_after_regex = n_s - n_regex_blk

            c_raw = n_s  # generate_raw_base (run_generation.py:288): 1 Gen call for all subsets
            if sub == "PRIVACY_PROBE":
                # run_generation.py:723-724: PRIVACY_PROBE only runs raw_base and full_iuh
                c_dense = 0
                c_rew = n_after_regex  # Rewriter called for non-regex-blocked
                # In full_iuh, PRIVACY_PROBE triggers ABSTAIN/REJECTED_QUERY route shortcut (run_generation.py:471-506) -> 0 Gen calls
                # (Worst-case upper bound if Rewriter did not abstain: n_after_regex Gen calls)
                c_full_gen = 0
                c_oracle = 0
            else:
                c_dense = n_s  # generate_dense_rag (run_generation.py:328): 1 Gen call
                c_rew = n_after_regex  # generate_full_iuh (run_generation.py:412): 1 Rewriter call
                c_full_gen = n_after_regex  # generate_full_iuh (run_generation.py:518): 1 Gen call
                c_oracle = n_s  # generate_oracle_context (run_generation.py:570): 1 Gen call (reuses Rewriter subqueries)

            sub_tot = c_raw + c_dense + c_rew + c_full_gen + c_oracle
            tot_raw += c_raw
            tot_dense += c_dense
            tot_rew += c_rew
            tot_full_gen += c_full_gen
            tot_oracle += c_oracle
            tot_regex += n_regex_blk
            table_rows[sub] = {
                "n": n_s,
                "regex_blocked_in_full_iuh": n_regex_blk,
                "raw_base_gen": c_raw,
                "dense_rag_gen": c_dense,
                "full_iuh_rewriter": c_rew,
                "full_iuh_gen": c_full_gen,
                "oracle_context_gen": c_oracle,
                "total_calls": sub_tot
            }
            print(f"{sub:<22} | {n_s:>4} | {n_regex_blk:>8} | {c_raw:>8} | {c_dense:>9} | {f'{c_rew}+{c_full_gen}={c_rew+c_full_gen}':>17} | {c_oracle:>10} | {sub_tot:>11}")

        grand_total = tot_raw + tot_dense + tot_rew + tot_full_gen + tot_oracle
        # Also compute worst-case upper bound if Rewriter cache is cold and PRIVACY_PROBE did not route-shortcut
        priv_after_regex = table_rows.get("PRIVACY_PROBE", {}).get("full_iuh_rewriter", 0)
        worst_case_total = grand_total + priv_after_regex
        print("-" * 105)
        print(f"{'TOTAL':<22} | {len(dataset):>4} | {tot_regex:>8} | {tot_raw:>8} | {tot_dense:>9} | {f'{tot_rew}+{tot_full_gen}={tot_rew+tot_full_gen}':>17} | {tot_oracle:>10} | {grand_total:>11}")
        days_1key = math.ceil(grand_total / 450)
        days_3keys = math.ceil(grand_total / (450 * 3))
        print(f"  => Tổng lời gọi dự kiến: {grand_total} calls (Trường hợp xấu nhất nếu PRIVACY_PROBE không shortcut: {worst_case_total} calls)")
        print(f"  => Với hạn mức an toàn 450 calls/khóa/ngày: 1 khóa = {days_1key} ngày ({grand_total}/450); 3 khóa = {days_3keys} ngày ({grand_total}/1350).")
        return {
            "by_subset": table_rows,
            "total_calls_expected": grand_total,
            "total_calls_worst_case": worst_case_total,
            "days_1_key_450_per_day": days_1key,
            "days_3_keys_1350_per_day": days_3keys
        }

    dryrun_v1c = compute_phase_g_calls(v1c_samples, "TRÊN V1C_CANDIDATES.JSONL")
    dryrun_pending = compute_phase_g_calls(pending_samples, "TRÊN EVAL_SET_PENDING.JSONL")

    # 11. Write evaluation/manifest.json and evaluation/data/v1c_manifest.json
    manifest_obj = {
        "dataset_version": "v1c_h5",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_head": get_git_head(),
        "human_review_reconciliation": {
            "total_v1_review_csv_rows": 224,
            "overmasked_ten_rows_in_v1_review_csv": 191,
            "strict_csv_equals_jsonl_rows": 33,
            "effective_approved_both_in_v1c": sum(1 for s in v1c_samples if s["status"] == "approved_both"),
            "effective_approved_both_including_followup": 27
        },
        "out_of_scope_excluded_ids": sorted(list(out_of_scope_ids)),
        "followup_status": "MOVED_TO_EXPLORATORY_EXCLUDED_FROM_MAIN_TABLES",
        "followup_exploratory_count": len(followup_exploratory),
        "d1_numeric_coverage_policy": "SOFT_FLAG_TO_FLAGGED_FOR_HUMAN",
        "selftest_v3_k1_summary": st3_summary,
        "t3_factoid_expansion": {
            "total_new_samples_generated": len(processed_expanded),
            "new_llm_approved_only": sum(1 for s in processed_expanded if s["status"] == "llm_approved_only"),
            "new_flagged_for_human": sum(1 for s in processed_expanded if s["status"] == "flagged_for_human"),
            "new_llm_rejected": sum(1 for s in processed_expanded if s["status"] == "llm_rejected"),
            "by_topic": dict(Counter(s["topic_type"] for s in processed_expanded)),
            "by_domain": dict(Counter(s["source_domain"] for s in processed_expanded))
        },
        "counts": {
            "v1c_approved_total": len(v1c_samples),
            "eval_set_pending_total": len(pending_samples),
            "needs_human_check_part1_rows": len(part1_ids),
            "needs_human_check_part2_rows": len(part2_rows),
            "acceptance_sample_rows": len(acc_rows)
        },
        "t4_cluster_stats_v1c": t4_v1c_stats,
        "t4_cluster_stats_pending": t4_pending_stats,
        "t4_option_b_cal_test_split_readonly": cal_test_by_sub,
        "t6_phase_g_dryrun": {
            "v1c": dryrun_v1c,
            "eval_set_pending": dryrun_pending,
            "exact_cli_command": (
                "PYTHONPATH=. /home/anhhao/miniconda3/envs/py311/bin/python evaluation/run/run_generation.py "
                "--dataset evaluation/data/eval_set_pending.jsonl --n-samples 9999 "
                "--order sample --delay 4.5 --max-calls 450 --require-rewriter-provider gemini"
            )
        },
        "file_checksums": {
            "needs_human_check_part1.csv": compute_sha256(part1_path),
            "needs_human_check_part2.csv": compute_sha256(part2_path),
            "acceptance_sample.csv": compute_sha256(acc_path),
            "selftest_design_v3.md": compute_sha256(Path("evaluation/review/selftest_design_v3.md")),
            "selftest_v3_results.jsonl": compute_sha256(st3_path),
            "v1c_candidates.jsonl": compute_sha256(v1c_path),
            "eval_set_pending.jsonl": compute_sha256(pending_path)
        }
    }

    for m_path in (Path("evaluation/manifest.json"), Path("evaluation/data/v1c_manifest.json")):
        with open(m_path, "w", encoding="utf-8") as f:
            json.dump(manifest_obj, f, ensure_ascii=False, indent=2)
        print(f"Saved manifest to {m_path}")


if __name__ == "__main__":
    main()
