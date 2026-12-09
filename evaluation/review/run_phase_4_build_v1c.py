#!/usr/bin/env python3
"""
Step S5 & S6: Build v1c Dataset, needs_human_check.csv, v1c_manifest.json, and acceptance_sample.csv (Task H4)
Rules (S5):
  - v1c_candidates.jsonl = samples with (human_approved or llm_approved)
    AND NOT llm_rejected
    AND NOT flagged by R1 two turns
    AND passed D1 (numeric_coverage)
    AND passed F1 (fact_entailment, since F1 passed S4 self-test: 0% clean FPR, 90% C3 sensitivity)
    AND passed Phase 1 / C5 deterministic name detector.
  - Status (5 values): approved_both | llm_approved_only | flagged_for_human | llm_rejected | det_failed
  - needs_human_check.csv: all flagged_for_human + human_approved_llm_disagrees,
    sorted by risk (CONTRADICTED > NOT_SUPPORTED/fact not entailed > turn disagreement > others),
    columns: id, subset, lý do, câu có vấn đề, trích bằng chứng, reviewer_verdict, notes (reviewer_verdict left blank).
Rules (S6):
  - acceptance_sample.csv: 60 stratified random samples (seed 31) from llm_approved_only, >=5 per subset if available;
    columns as needs_human_check + passage_full<=1500 (PII masked).
"""

import csv
import json
import random
import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
from typing import Dict, List, Any, Tuple

from evaluation.judge.tasks import mask_pii_for_display
from evaluation.data_gen.split_dataset import build_connected_components
from evaluation.review.run_selftest_v2 import (
    check_d1_numeric_coverage,
    check_c5_name_detector,
)
from evaluation.review.run_phase_2_review import split_sentences_deterministic
from evaluation.review.review_prompts import (
    SYSTEM_R1_FORWARD, PROMPT_R1_FORWARD_TMPL,
    SYSTEM_R1_ADVERSARIAL, PROMPT_R1_ADVERSARIAL_TMPL,
)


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


def get_r1_problematic_sentence_and_quote(sample: Dict[str, Any], parents_cache: Dict[str, Any]) -> Tuple[str, str, int]:
    """
    Extracts the problematic sentence, evidence quote, and risk tier from cached R1 outputs if available.
    Risk tiers:
      1 = CONTRADICTED
      2 = NOT_SUPPORTED / fact not entailed
      3 = Turn disagreement (Forward != Adversarial)
      4 = Other deterministic / out-of-scope flags
    """
    p_ids = sample.get("ground_truth_parent_ids", [])
    passage = " ".join(parents_cache.get(pid, {}).get("content", "") for pid in p_ids)
    q = sample.get("question", "")
    ans = sample.get("ground_truth_answer", "")
    sents = split_sentences_deterministic(ans)
    s_fmt = "\n".join(f"{i+1}. {st}" for i, st in enumerate(sents))

    fwd_p = PROMPT_R1_FORWARD_TMPL.format(passage=passage, question=q, answer=ans, sentences_list=s_fmt)
    adv_p = PROMPT_R1_ADVERSARIAL_TMPL.format(passage=passage, question=q, answer=ans, sentences_list=s_fmt)

    def get_ck(pv, sys_inst, p_txt):
        return hashlib.sha256(f"gemini-3.5-flash-lite|{pv}|{sys_inst}\n{p_txt}".encode("utf-8")).hexdigest()

    ck_fwd = get_ck("r1_fwd_v1", SYSTEM_R1_FORWARD, fwd_p)
    ck_adv = get_ck("r1_adv_v1", SYSTEM_R1_ADVERSARIAL, adv_p)

    prob_sents = []
    quotes = []
    has_contra = False
    has_unsupp = False

    for ck in (ck_fwd, ck_adv):
        cf = Path(f"evaluation/review/cache/{ck}.json")
        if cf.exists():
            try:
                data = json.load(open(cf, encoding="utf-8"))
                s_list = data.get("sentences") or data.get("evaluation") or data.get("evaluations") or data.get("evaluation_results") or data.get("evaluation_details") or data.get("sentences_evaluation") or []
                if isinstance(s_list, list):
                    for it in s_list:
                        if not isinstance(it, dict):
                            continue
                        v = str(it.get("verdict") or it.get("status") or "").upper()
                        st_txt = it.get("sentence") or it.get("statement") or it.get("sentence_text") or it.get("statement_text") or ""
                        qt_txt = it.get("exact_quote") or ""
                        if "CONTRADICT" in v:
                            has_contra = True
                            if st_txt and st_txt not in prob_sents:
                                prob_sents.append(st_txt)
                            if qt_txt and qt_txt not in quotes:
                                quotes.append(qt_txt)
                        elif any(k in v for k in "UNSUPPORT,NOT_SUPPORT,NOT_ENOUGH,PARTIAL".split(",")):
                            has_unsupp = True
                            if st_txt and st_txt not in prob_sents:
                                prob_sents.append(st_txt)
                            if qt_txt and qt_txt not in quotes:
                                quotes.append(qt_txt)
            except Exception:
                pass

    det = sample.get("llm_review_details", {})
    fv = det.get("fwd_verdict") or det.get("r1_fwd_verdict") or ""
    av = det.get("adv_verdict") or det.get("r1_adv_verdict") or ""
    if "CONTRADICT" in fv or "CONTRADICT" in av:
        has_contra = True

    if has_contra:
        risk = 1
    elif has_unsupp:
        risk = 2
    elif fv and av and fv != av:
        risk = 3
    else:
        risk = 4

    prob_str = " | ".join(prob_sents) if prob_sents else ans
    quote_str = " | ".join(quotes) if quotes else " | ".join(sample.get("evidence_spans", []))
    return prob_str, quote_str, risk


def main():
    print("=== S5 & S6: BUILDING V1C, NEEDS_HUMAN_CHECK.CSV, MANIFEST, AND ACCEPTANCE_SAMPLE.CSV ===")

    with open("evaluation/review/phase_2_review_results.jsonl", "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]

    with open("evaluation/data/parent_content_cache.json", "r", encoding="utf-8") as f:
        parents_cache = json.load(f)

    # Load Type 3 IDs from S2 strict CSV vs JSONL check
    with open("evaluation/data/v1_human_edits_strict.csv", "r", encoding="utf-8") as f:
        strict_type3_ids = {row["id"] for row in csv.DictReader(f)}

    v1c_samples = []
    needs_human_items = []
    status_by_subset: Dict[str, Counter] = {}
    overall_status_counts = Counter()

    for s in samples:
        sid = s["id"]
        sub = s["subset"]
        q = s["question"]
        ans = s["ground_truth_answer"]
        ev_spans = s.get("evidence_spans", [])
        status_by_subset.setdefault(sub, Counter())

        # Effective LLM verdict (including S1 R1 rerun on the 4 flag_news_or_contest samples)
        llm_v = s.get("llm_verdict_r1") or s.get("llm_verdict", "unknown")
        det_p1_failed = (s.get("status") == "det_failed")
        news_contest = bool(s.get("flag_news_or_contest"))

        # Check D1 (numeric_coverage)
        d1_passed, ev_nums, d1_missing = check_d1_numeric_coverage(ev_spans, ans)

        # Check C5 (deterministic name detector)
        c5_passed, c5_names, c5_reason = check_c5_name_detector(q, sub)

        # Check F1 (fact_entailment) for factual subsets
        f1_res = s.get("f1_result")
        f1_passed = f1_res["f1_passed"] if f1_res is not None else True
        f1_unentailed = []
        if f1_res and not f1_passed:
            for fd in f1_res.get("fact_details", []):
                if fd.get("final_entailed") != "YES":
                    f1_unentailed.append(fd.get("fact_text", ""))

        # Determine final status (5 values: approved_both | llm_approved_only | flagged_for_human | llm_rejected | det_failed)
        reasons = []
        risk_tier = 4
        prob_sent = ""
        ev_quote = ""

        if llm_v == "llm_rejected":
            final_status = "llm_rejected"
            prob_sent, ev_quote, r_tier = get_r1_problematic_sentence_and_quote(s, parents_cache)
            risk_tier = 1
            reasons.append(f"LLM_REJECTED (fwd={s.get('llm_review_details', {}).get('fwd_verdict') or s.get('llm_review_details', {}).get('r1_fwd_verdict')}, adv={s.get('llm_review_details', {}).get('adv_verdict') or s.get('llm_review_details', {}).get('r1_adv_verdict')})")
            if not d1_passed:
                reasons.append(f"D1_MISSING_NUMS:{d1_missing}")
            if news_contest:
                reasons.append("OUT_OF_SCOPE_NEWS_OR_CONTEST")
        elif det_p1_failed or news_contest or (not d1_passed) or (not c5_passed):
            final_status = "det_failed"
            prob_sent = ans if not d1_passed else q
            ev_quote = " | ".join(ev_spans)
            risk_tier = 4
            if det_p1_failed:
                reasons.append("PHASE1_DET_FAILED:" + ";".join(s.get("det_fail_reasons", [])))
            if news_contest:
                reasons.append("OUT_OF_SCOPE_NEWS_OR_CONTEST")
            if not d1_passed:
                reasons.append(f"D1_NUMERIC_COVERAGE_FAILED(missing={d1_missing})")
            if not c5_passed:
                reasons.append(f"C5_NAME_DETECTOR_FAILED({c5_reason})")
        elif llm_v != "llm_approved" or (not f1_passed):
            final_status = "flagged_for_human"
            prob_sent, ev_quote, r_tier = get_r1_problematic_sentence_and_quote(s, parents_cache)
            if not f1_passed:
                risk_tier = min(r_tier, 2)
                reasons.append(f"F1_FACT_NOT_ENTAILED({f1_res['entailed_count']}/{f1_res['total_facts']})")
                prob_sent = " | ".join(f1_unentailed)
                ev_quote = ans
            else:
                risk_tier = r_tier
                det = s.get("llm_review_details", {})
                reasons.append(f"R1_FLAGGED(fwd={det.get('fwd_verdict')}, adv={det.get('adv_verdict')})")
        else:
            # Passed LLM review, R1 two turns, D1, F1, and C5 name detector!
            # Distinguish approved_both vs llm_approved_only based on S2 strict CSV vs JSONL check
            if sid not in strict_type3_ids:
                final_status = "approved_both"
            else:
                final_status = "llm_approved_only"

        status_by_subset[sub][final_status] += 1
        overall_status_counts[final_status] += 1

        record_out = dict(s)
        record_out["status"] = final_status
        record_out["d1_passed"] = d1_passed
        record_out["f1_passed"] = f1_passed
        record_out["c5_name_passed"] = c5_passed

        if final_status in ("approved_both", "llm_approved_only"):
            record_out["review_status"] = "approved"
            v1c_samples.append(record_out)
        else:
            # All non-approved samples (flagged_for_human + human_approved_llm_disagrees) go to needs_human_check.csv
            needs_human_items.append({
                "risk_tier": risk_tier,
                "id": sid,
                "subset": sub,
                "lý do": mask_pii_for_display("; ".join(reasons)),
                "câu có vấn đề": mask_pii_for_display(prob_sent),
                "trích bằng chứng": mask_pii_for_display(ev_quote),
                "reviewer_verdict": "",
                "notes": ""
            })

    # Sort needs_human_check by risk_tier (1: CONTRADICTED > 2: NOT_SUPPORTED/fact not entailed > 3: turn disagreement > 4: others), then by ID
    needs_human_items.sort(key=lambda x: (x["risk_tier"], x["id"]))
    needs_human_rows = [
        {k: v for k, v in item.items() if k != "risk_tier"}
        for item in needs_human_items
    ]

    # Recompute Union-Find connected-component cluster_id for v1c_samples (preserving cluster_id_legacy)
    v1c_samples, _, _ = build_connected_components(v1c_samples)

    v1c_path = Path("evaluation/data/v1c_candidates.jsonl")
    needs_human_path = Path("evaluation/data/needs_human_check.csv")
    acceptance_path = Path("evaluation/data/acceptance_sample.csv")
    manifest_path = Path("evaluation/data/v1c_manifest.json")

    with open(v1c_path, "w", encoding="utf-8") as f:
        for item in v1c_samples:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    nh_fields = "id,subset,lý do,câu có vấn đề,trích bằng chứng,reviewer_verdict,notes".split(",")
    with open(needs_human_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=nh_fields)
        writer.writeheader()
        writer.writerows(needs_human_rows)

    print("\n=== BẢNG S5: SUBSET x 5 STATUS TRÊN 224 MẪU ===")
    statuses_5 = "approved_both,llm_approved_only,flagged_for_human,llm_rejected,det_failed".split(",")
    header = f"{'Subset':<22} | " + " | ".join(f"{st:<17}" for st in statuses_5) + " | Eligible (v1c)"
    print(header)
    print("-" * len(header))
    for sub in sorted(status_by_subset.keys()):
        cnts = status_by_subset[sub]
        elig = cnts["approved_both"] + cnts["llm_approved_only"]
        row_str = f"{sub:<22} | " + " | ".join(f"{cnts[st]:<17}" for st in statuses_5) + f" | {elig}"
        print(row_str)
    print("-" * len(header))
    tot_elig = overall_status_counts["approved_both"] + overall_status_counts["llm_approved_only"]
    tot_str = f"{'TOTAL':<22} | " + " | ".join(f"{overall_status_counts[st]:<17}" for st in statuses_5) + f" | {tot_elig}"
    print(tot_str)
    print(f"\nTotal v1c_candidates.jsonl samples: {len(v1c_samples)}")
    print(f"Total needs_human_check.csv rows (excluding header): {len(needs_human_rows)}")

    # === STEP S6: STRATIFIED ACCEPTANCE SAMPLE (60 SAMPLES FROM llm_approved_only, SEED 31) ===
    llm_only_pool = [s for s in v1c_samples if s["status"] == "llm_approved_only"]
    by_sub_pool: Dict[str, List[Dict[str, Any]]] = {}
    for s in llm_only_pool:
        by_sub_pool.setdefault(s["subset"], []).append(s)

    rng = random.Random(31)
    selected_acceptance = []
    remaining_for_quota = []

    # Step 1: Take >= 5 per subset if available (or all if < 5)
    # Allocate proportionally above minimum 5 to reach 60 total
    target_total = 60
    min_per_sub = 5
    subsets_sorted = sorted(by_sub_pool.keys())

    # First guarantee min(5, len(pool)) per subset
    alloc = {}
    for sub in subsets_sorted:
        alloc[sub] = min(min_per_sub, len(by_sub_pool[sub]))

    rem_needed = target_total - sum(alloc.values())
    # Distribute remaining proportionally to remaining capacity
    while rem_needed > 0:
        capacities = {sub: len(by_sub_pool[sub]) - alloc[sub] for sub in subsets_sorted if len(by_sub_pool[sub]) > alloc[sub]}
        if not capacities:
            break
        # Pick subset with largest remaining capacity
        best_sub = max(capacities.keys(), key=lambda k: (capacities[k], k))
        alloc[best_sub] += 1
        rem_needed -= 1

    for sub in subsets_sorted:
        pool_sub = sorted(by_sub_pool[sub], key=lambda x: x["id"])
        k_take = alloc[sub]
        chosen = rng.sample(pool_sub, k_take)
        selected_acceptance.extend(chosen)

    selected_acceptance.sort(key=lambda x: x["id"])

    acc_rows = []
    for s in selected_acceptance:
        p_ids = s.get("ground_truth_parent_ids", [])
        passage_raw = " ".join(parents_cache.get(pid, {}).get("content", "") for pid in p_ids)
        passage_masked = mask_pii_for_display(passage_raw)[:1500]
        qa_display = f"Q: {s['question']} | A: {s['ground_truth_answer']}"
        ev_display = " | ".join(s.get("evidence_spans", []))
        acc_rows.append({
            "id": s["id"],
            "subset": s["subset"],
            "lý do": "STRATIFIED_ACCEPTANCE_SAMPLE_LLM_APPROVED_ONLY (seed=31)",
            "câu có vấn đề": mask_pii_for_display(qa_display),
            "trích bằng chứng": mask_pii_for_display(ev_display),
            "reviewer_verdict": "",
            "notes": "",
            "passage_full": passage_masked
        })

    acc_fields = "id,subset,lý do,câu có vấn đề,trích bằng chứng,reviewer_verdict,notes,passage_full".split(",")
    with open(acceptance_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=acc_fields)
        writer.writeheader()
        writer.writerows(acc_rows)

    print("\n=== BẢNG S6: PHÂN BỐ MẪU CHẤP NHẬN (acceptance_sample.csv, n=60, seed=31) ===")
    acc_counts = Counter(r["subset"] for r in acc_rows)
    for sub in sorted(status_by_subset.keys()):
        print(f"  - {sub:<22}: {acc_counts[sub]} mẫu (trên tổng {len(by_sub_pool.get(sub, []))} mẫu llm_approved_only)")
    print(f"  TOTAL acceptance_sample.csv: {len(acc_rows)} mẫu")

    # Build v1c_manifest.json
    v1c_sub_dist = Counter(s["subset"] for s in v1c_samples)
    manifest_data = {
        "dataset_version": "v1c_h4",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_head": get_git_head(),
        "total_input_samples": len(samples),
        "total_v1c_eligible_samples": len(v1c_samples),
        "status_counts_5": dict(overall_status_counts),
        "subset_x_status": {sub: dict(cnts) for sub, cnts in sorted(status_by_subset.items())},
        "v1c_subset_distribution": dict(sorted(v1c_sub_dist.items())),
        "needs_human_check_count": len(needs_human_rows),
        "acceptance_sample_count": len(acc_rows),
        "acceptance_sample_by_subset": dict(sorted(acc_counts.items())),
        "reviewer_configuration": {
            "primary_model": "gemini-3.5-flash-lite",
            "fallback_model": "gemma-4-31b-it",
            "temperature": 0.0,
            "prompt_versions": {
                "R1_forward": "r1_fwd_v1",
                "R1_adversarial": "r1_adv_v1",
                "U1_unanswerable": "u1_v1",
                "A1_arithmetic": "a1_v1",
                "P1_privacy": "p1_v1",
                "F1_fact_entailment": "f1_v1"
            }
        },
        "selftest_v2_summary": {
            "d1_clean_pass_rate": "46/50 (92.0%)",
            "d1_c3_caught_all": "3/10 (30.0%), 3/3 (100.0%) on C3 with dropped numbers",
            "f1_clean_fpr": "0/50 (0.0%, Wilson 95%: [0.0%, 7.1%]) - PASSED (<=15%)",
            "f1_c3_sensitivity": "9/10 (90.0%, Wilson 95%: [59.6%, 98.2%]) - PASSED (>=8/10)",
            "f1_c1_sensitivity": "10/10 (100.0%, Wilson 95%: [72.2%, 100.0%])",
            "c5_det_sensitivity": "10/10 (100.0%, Wilson 95%: [72.2%, 100.0%])",
            "c5_det_clean_fpr": "0/50 (0.0%, Wilson 95%: [0.0%, 7.1%])",
            "f1_gating_status": "PASSED"
        },
        "file_checksums": {
            "v1_candidates.jsonl": compute_sha256(Path("evaluation/data/v1_candidates.jsonl")),
            "v1_human_final.jsonl": compute_sha256(Path("evaluation/data/v1_human_final.jsonl")),
            "v1_det_checked.jsonl": compute_sha256(Path("evaluation/data/v1_det_checked.jsonl")),
            "v1_human_edits_strict.csv": compute_sha256(Path("evaluation/data/v1_human_edits_strict.csv")),
            "selftest_design.md": compute_sha256(Path("evaluation/review/selftest_design.md")),
            "selftest_design_v2.md": compute_sha256(Path("evaluation/review/selftest_design_v2.md")),
            "selftest_results.jsonl": compute_sha256(Path("evaluation/review/selftest_results.jsonl")),
            "selftest_v2_results.jsonl": compute_sha256(Path("evaluation/review/selftest_v2_results.jsonl")),
            "phase_2_review_results.jsonl": compute_sha256(Path("evaluation/review/phase_2_review_results.jsonl")),
            "v1c_candidates.jsonl": compute_sha256(v1c_path),
            "needs_human_check.csv": compute_sha256(needs_human_path),
            "acceptance_sample.csv": compute_sha256(acceptance_path)
        }
    }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {manifest_path} successfully.")


if __name__ == "__main__":
    main()
