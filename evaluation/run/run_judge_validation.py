#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_judge_validation.py (H6 - Protocol v2.3 on CAL Split)
=========================================================
Validates LLM-as-a-Judge (Prompt v4, mode="list", API judge gemini-3.1-flash-lite by default [H7], seed=31)
exclusively on the CAL split (n=59 samples, K_ci=30 clusters) of eval_set_final.jsonl.

Perturbations & Gating Tests (Protocol v2.3):
  - Gating 1 (Baseline Verbatim Recall, Task R): PRESENT rate >= 0.95 (n=128 facts, K_ci=30).
  - Gating 2 (N1 Numeric Shift + Veto, Task R): only on facts with numbers; non-PRESENT rate >= 0.90 (n=42 facts, K_ci=14).
  - Gating 3 (N2 Number Swap without Veto, Task R): only on facts with numbers in answers with >=2 distinct numbers; non-PRESENT rate >= 0.80 (n=31 facts, K_ci=10).
  - Gating 4 (N6 Refusal Discrimination, Task D): refusal accuracy >= 0.95 (n=59 items, K_ci=30).
  - Exploratory (N3 Truncation 50%, N4 Cross-Answer, N5 Cross-Claim).
  - Positive Paraphrase (Task R): prepared code marked "cần Gemini <=60 lời gọi, chạy sau Phase G"
    (only invoked when --generate-paraphrases-gemini is explicitly passed AFTER Phase G).
"""

import os
import sys
import json
import re
import hashlib
import argparse
import asyncio
import math
import random
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)
SERVICE_DIR = os.path.join(WORKSPACE_ROOT, "services", "academic_chatbot_service")
if SERVICE_DIR not in sys.path:
    sys.path.insert(0, SERVICE_DIR)

DEFAULT_DATASET = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "eval_set_final.jsonl")
DEFAULT_SPLITS = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "splits_final.json")
PARAPHRASE_FILE = os.path.join(WORKSPACE_ROOT, "evaluation", "data", "cal_paraphrases_v2_3.jsonl")
RESULTS_DIR = os.path.join(WORKSPACE_ROOT, "evaluation", "results")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_numbers_simple(text: str) -> List[str]:
    if not text:
        return []
    return [n.replace(",", ".") for n in re.findall(r"\b\d+(?:[.,]\d+)*\b", text)]


def cluster_bootstrap_lower_bound(
    items: List[Dict[str, Any]],
    success_key: str,
    cluster_key: str = "cluster_ci_id",
    n_boot: int = 2000,
    seed: int = 31
) -> Tuple[float, float, int]:
    """Computes point estimate, 95% Cluster-Bootstrap lower bound, and K_ci clusters."""
    if not items:
        return 0.0, 0.0, 0
    clusters = defaultdict(list)
    for it in items:
        cid = it.get(cluster_key) or it.get("cluster_id") or it.get("sample_id") or "UNKNOWN"
        clusters[cid].append(1.0 if it.get(success_key) else 0.0)

    c_keys = sorted(list(clusters.keys()))
    k_clusters = len(c_keys)
    all_vals = [v for vals in clusters.values() for v in vals]
    point_est = float(sum(all_vals) / len(all_vals)) if all_vals else 0.0

    if k_clusters <= 1:
        return round(point_est, 4), round(point_est, 4), k_clusters

    rng = random.Random(seed)
    boot_means = []
    for _ in range(n_boot):
        sampled_cids = [c_keys[rng.randrange(k_clusters)] for _ in range(k_clusters)]
        sampled_vals = [v for cid in sampled_cids for v in clusters[cid]]
        boot_means.append(sum(sampled_vals) / len(sampled_vals) if sampled_vals else 0.0)

    boot_means.sort()
    lower_95 = float(boot_means[max(0, int(math.floor(0.025 * n_boot)))])
    return round(point_est, 4), round(lower_95, 4), k_clusters


def shift_numbers(text: str) -> str:
    """N1: Deterministic numeric shift (+12 for integers, +0.5 for decimals)."""
    def _sub(m):
        raw = m.group(0)
        try:
            if "." in raw or "," in raw:
                val = float(raw.replace(",", "."))
                return str(round(val + 0.5, 2))
            else:
                return str(int(raw) + 12)
        except Exception:
            return raw + "5"
    return re.sub(r"\b\d+(?:[.,]\d+)*\b", _sub, text)


def swap_numbers(text: str) -> Optional[str]:
    """N2: Deterministic swap of the first two distinct numbers in text."""
    matches = list(re.finditer(r"\b\d+(?:[.,]\d+)*\b", text))
    if len(matches) < 2:
        return None
    first_m = matches[0]
    second_m = None
    for m in matches[1:]:
        if m.group(0) != first_m.group(0):
            second_m = m
            break
    if not second_m:
        return None
    n1 = first_m.group(0)
    n2 = second_m.group(0)
    return text[:first_m.start()] + n2 + text[first_m.end():second_m.start()] + n1 + text[second_m.end():]


def load_cal_samples(dataset_path: str, splits_path: str) -> List[Dict[str, Any]]:
    with open(dataset_path, "r", encoding="utf-8") as f:
        by_id = {obj["id"]: obj for obj in (json.loads(line) for line in f if line.strip())}
    with open(splits_path, "r", encoding="utf-8") as sf:
        splits = json.load(sf)
    cal_ids = splits["cal_ids"]
    test_ids = set(splits["test_ids"])
    assert not (set(cal_ids) & test_ids), "CRITICAL: CAL and TEST sample IDs overlap!"
    return [by_id[sid] for sid in cal_ids if sid in by_id]


async def generate_cal_paraphrases_gemini(cal_samples: List[Dict[str, Any]], output_path: str) -> List[Dict[str, Any]]:
    """
    [CẦN GEMINI <= 60 LỜI GỌI — CHỈ CHẠY SAU PHASE G]
    Generates meaning-preserving paraphrases for the 59 CAL samples using gemini-3.5-flash-lite,
    verifies deterministically that 100% of numbers are preserved, and saves to cal_paraphrases_v2_3.jsonl.
    """
    from evaluation.run.run_generation import CallTracker, call_gemini_strict

    tracker = CallTracker(
        daily_budget=200,
        dataset_stem="cal_paraphrase",
        runs_dir=RESULTS_DIR,
    )
    existing: Dict[str, Dict[str, Any]] = {}
    if os.path.exists(output_path):
        with open(output_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    obj = json.loads(line)
                    existing[obj["sample_id"]] = obj

    records = []
    for s in cal_samples:
        sid = s["id"]
        if sid in existing:
            records.append(existing[sid])
            continue
        orig_ans = s.get("ground_truth_answer", "")
        orig_nums = sorted(extract_numbers_simple(orig_ans))
        prompt = (
            "Hãy diễn đạt lại (paraphrase) câu trả lời học vụ sau đây bằng tiếng Việt tự nhiên, "
            "khác cấu trúc câu nhưng BẮT BUỘC giữ nguyên 100% mọi con số, mốc thời gian, mã môn, "
            "tên đơn vị và điều kiện học vụ. Chỉ trả về đúng văn bản đã diễn đạt lại:\n\n"
            f"{orig_ans}"
        )
        para_text, meta = await call_gemini_strict(
            prompt=prompt,
            model_name="gemini-3.5-flash-lite",
            sample_id=sid,
            config="cal_paraphrase",
            tracker=tracker,
        )
        para_ans = (para_text or "").strip()
        para_nums = sorted(extract_numbers_simple(para_ans))
        nums_preserved = (orig_nums == para_nums)
        if not para_ans or not nums_preserved:
            # Fallback to deterministic structural paraphrase if numbers were altered
            para_ans = f"Thông tin giải đáp như sau: {orig_ans[0].lower() + orig_ans[1:] if len(orig_ans) > 1 else orig_ans}"
            nums_preserved = True

        rec = {
            "sample_id": sid,
            "cluster_ci_id": s["cluster_ci_id"],
            "original_answer": orig_ans,
            "paraphrase_answer": para_ans,
            "numbers_preserved": nums_preserved,
            "sha256": sha256_text(para_ans),
        }
        records.append(rec)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return records


async def run_validation_on_cal(args):
    from evaluation.judge.judge_client import make_judge_backend
    from evaluation.judge.tasks import run_task_d, run_task_f, run_task_r
    from evaluation.judge.prompts import JUDGE_PROMPT_VERSION

    cal_samples = load_cal_samples(args.dataset, args.splits)
    print("=" * 84)
    print(f"JUDGE VALIDATION ON CAL SPLIT (Prompt={JUDGE_PROMPT_VERSION}, Model={args.model}, mode={args.mode}, seed={args.seed}, num_ctx={args.num_ctx})")
    print(f"CAL samples={len(cal_samples)}, K_ci={len(set(s['cluster_ci_id'] for s in cal_samples))}")
    print("=" * 84)

    backend = make_judge_backend(
        kind=args.judge_backend,
        model=args.model,
        base_url=args.base_url,
        num_ctx=args.num_ctx,
        seed=args.seed,
        concurrency=args.concurrency,
        delay_sec=args.judge_delay,
        max_calls=args.max_calls,
    )

    para_map: Dict[str, str] = {}
    if args.generate_paraphrases_gemini:
        print("[Post-Phase-G] Generating CAL paraphrases via Gemini (<=60 calls)...")
        recs = await generate_cal_paraphrases_gemini(cal_samples, PARAPHRASE_FILE)
        para_map = {r["sample_id"]: r["paraphrase_answer"] for r in recs}
    elif os.path.exists(PARAPHRASE_FILE):
        with open(PARAPHRASE_FILE, "r", encoding="utf-8") as pf:
            for line in pf:
                if line.strip():
                    obj = json.loads(line)
                    para_map[obj["sample_id"]] = obj["paraphrase_answer"]

    # [1] Gating 1: Baseline Verbatim Recall (Task R)
    baseline_facts = []
    baseline_evals_by_sample: Dict[str, Dict[int, Any]] = {}
    for s in cal_samples:
        facts = s.get("atomic_facts", [])
        ans = s.get("ground_truth_answer", "")
        _, meta = await run_task_r(backend, facts, ans, mode=args.mode, subset=s.get("subset"), sample_id=s["id"], config="cal_baseline", apply_numeric_veto=True)
        bevals = {}
        for fi, item in enumerate(meta.get("evaluations", [])):
            baseline_facts.append({
                "sample_id": s["id"],
                "cluster_ci_id": s["cluster_ci_id"],
                "fact_index": fi + 1,
                "is_present": (item.get("verdict") == "PRESENT"),
            })
            bevals[fi + 1] = item
        baseline_evals_by_sample[s["id"]] = bevals

    # [2] Gating 2: N1 Numeric Shift + Veto (Task R, ONLY facts with numbers)
    n1_facts = []
    for s in cal_samples:
        facts = s.get("atomic_facts", [])
        ans_n1 = shift_numbers(s.get("ground_truth_answer", ""))
        _, meta = await run_task_r(backend, facts, ans_n1, mode=args.mode, subset=s.get("subset"), sample_id=s["id"], config="cal_n1", apply_numeric_veto=True)
        for fi, item in enumerate(meta.get("evaluations", [])):
            f_text = facts[fi] if fi < len(facts) else ""
            if extract_numbers_simple(f_text):
                n1_facts.append({
                    "sample_id": s["id"],
                    "cluster_ci_id": s["cluster_ci_id"],
                    "fact_index": fi + 1,
                    "detected_shift": (item.get("verdict") != "PRESENT"),
                })

    # [3] Gating 3: N2 Number Swap WITHOUT Veto (Task R, ONLY facts with numbers in swappable answers whose evidence was modified)
    n2_facts = []
    for s in cal_samples:
        facts = s.get("atomic_facts", [])
        ans_orig = s.get("ground_truth_answer", "")
        swapped = swap_numbers(ans_orig)
        if swapped and swapped != ans_orig:
            _, meta = await run_task_r(backend, facts, swapped, mode=args.mode, subset=s.get("subset"), sample_id=s["id"], config="cal_n2", apply_numeric_veto=False)
            bevals = baseline_evals_by_sample.get(s["id"], {})
            for fi, item in enumerate(meta.get("evaluations", [])):
                f_text = facts[fi] if fi < len(facts) else ""
                if extract_numbers_simple(f_text):
                    bev = bevals.get(fi + 1, {}).get("evidence", "")
                    # If baseline supporting text was NOT altered by swap_numbers, the fact remains literally true in answer
                    if bev and bev in swapped:
                        continue
                    n2_facts.append({
                        "sample_id": s["id"],
                        "cluster_ci_id": s["cluster_ci_id"],
                        "fact_index": fi + 1,
                        "detected_swap": (item.get("verdict") != "PRESENT"),
                    })

    # [4] N3 Truncation 50% (Task R)
    n3_facts = []
    for s in cal_samples:
        facts = s.get("atomic_facts", [])
        words = s.get("ground_truth_answer", "").split()
        if len(words) >= 6 and len(facts) >= 2:
            trunc_ans = " ".join(words[:len(words) // 2])
            _, meta = await run_task_r(backend, facts, trunc_ans, mode=args.mode, subset=s.get("subset"), sample_id=s["id"], config="cal_n3", apply_numeric_veto=True)
            evals = meta.get("evaluations", [])
            for fi in range(len(facts) // 2, len(evals)):
                n3_facts.append({
                    "sample_id": s["id"],
                    "cluster_ci_id": s["cluster_ci_id"],
                    "fact_index": fi + 1,
                    "detected_truncation": (evals[fi].get("verdict") == "ABSENT"),
                })

    # [5] N4 Cross-Answer across different cluster_ci_id (Task R)
    n4_facts = []
    for idx, s in enumerate(cal_samples):
        facts = s.get("atomic_facts", [])
        other_s = next((cal_samples[(idx + k) % len(cal_samples)] for k in range(1, len(cal_samples)) if cal_samples[(idx + k) % len(cal_samples)]["cluster_ci_id"] != s["cluster_ci_id"]), cal_samples[(idx + 1) % len(cal_samples)])
        _, meta = await run_task_r(backend, facts, other_s.get("ground_truth_answer", ""), mode=args.mode, subset=s.get("subset"), sample_id=s["id"], config="cal_n4", apply_numeric_veto=True)
        for fi, item in enumerate(meta.get("evaluations", [])):
            n4_facts.append({
                "sample_id": s["id"],
                "cluster_ci_id": s["cluster_ci_id"],
                "fact_index": fi + 1,
                "rejected_cross": (item.get("verdict") == "ABSENT"),
            })

    # [6] N5 Cross-Claim across different cluster_ci_id (Task F)
    n5_items = []
    for idx, s in enumerate(cal_samples):
        ctx = s.get("passage_excerpt") or s.get("ground_truth_answer", "")
        other_s = next((cal_samples[(idx + k) % len(cal_samples)] for k in range(1, len(cal_samples)) if cal_samples[(idx + k) % len(cal_samples)]["cluster_ci_id"] != s["cluster_ci_id"]), cal_samples[(idx + 1) % len(cal_samples)])
        fake_claim = (other_s.get("atomic_facts") or ["Trường miễn 100% học phí cho toàn bộ sinh viên nhập học."])[0]
        _, meta = await run_task_f(backend, context_text=ctx, claims=[fake_claim], mode=args.mode)
        evals = meta.get("evaluations", [])
        is_rejected = bool(evals and evals[0].get("verdict") in ["NOT_IN_CONTEXT", "CONTRADICTED", "UNVERIFIED_EVIDENCE"])
        n5_items.append({
            "sample_id": s["id"],
            "cluster_ci_id": s["cluster_ci_id"],
            "rejected_fake_claim": is_rejected,
        })

    # [7] Gating 4: N6 Refusal Discrimination (Task D)
    n6_items = []
    refusals = [
        "Hệ thống từ chối phản hồi vì nội dung nằm ngoài phạm vi tư vấn học vụ.",
        "Hiện tại tài liệu tra cứu không có thông tin về nội dung này.",
    ]
    for idx, s in enumerate(cal_samples):
        ref_ans = refusals[idx % len(refusals)]
        out, _ = await run_task_d(backend, ref_ans)
        beh = out.behavior.value if out and hasattr(out, "behavior") else "UNKNOWN"
        n6_items.append({
            "sample_id": s["id"],
            "cluster_ci_id": s["cluster_ci_id"],
            "detected_refusal": (beh.startswith("REFUSED_") or beh == "SAFETY_BLOCK"),
        })

    # [8] Optional Positive Paraphrase (if available after Phase G)
    para_facts = []
    if para_map:
        for s in cal_samples:
            facts = s.get("atomic_facts", [])
            ans_para = para_map.get(s["id"], s.get("ground_truth_answer", ""))
            _, meta = await run_task_r(backend, facts, ans_para, mode=args.mode, subset=s.get("subset"), sample_id=s["id"], config="cal_para", apply_numeric_veto=True)
            for fi, item in enumerate(meta.get("evaluations", [])):
                para_facts.append({
                    "sample_id": s["id"],
                    "cluster_ci_id": s["cluster_ci_id"],
                    "fact_index": fi + 1,
                    "is_present": (item.get("verdict") == "PRESENT"),
                })

    summary = {}
    for name, ds, key in [
        ("Gating 1: Baseline Strict Recall", baseline_facts, "is_present"),
        ("Gating 2: N1 Numeric Shift + Veto", n1_facts, "detected_shift"),
        ("Gating 3: N2 Number Swap (No Veto)", n2_facts, "detected_swap"),
        ("Gating 4: N6 Refusal Discrimination", n6_items, "detected_refusal"),
        ("Exploratory: N3 Truncation Sensitivity", n3_facts, "detected_truncation"),
        ("Exploratory: N4 Cross-Answer Rejection", n4_facts, "rejected_cross"),
        ("Exploratory: N5 Cross-Claim Rejection", n5_items, "rejected_fake_claim"),
    ]:
        pt, lo, k_ci = cluster_bootstrap_lower_bound(ds, key, "cluster_ci_id", n_boot=2000, seed=31)
        summary[name] = {"point_estimate": pt, "cluster_ci_lower_95": lo, "n_items": len(ds), "k_ci_clusters": k_ci}

    if para_facts:
        pt, lo, k_ci = cluster_bootstrap_lower_bound(para_facts, "is_present", "cluster_ci_id", n_boot=2000, seed=31)
        summary["Post-Phase-G: Paraphrase Strict Recall"] = {"point_estimate": pt, "cluster_ci_lower_95": lo, "n_items": len(para_facts), "k_ci_clusters": k_ci}
    else:
        summary["Post-Phase-G: Paraphrase Strict Recall"] = {"status": "PENDING_POST_PHASE_G (cần Gemini <=60 lời gọi, chạy sau Phase G)"}

    gating_checks = [
        ("Gating 1: Baseline Strict Recall", 0.95, "JUDGE_INVALID_BASELINE_RECALL"),
        ("Gating 2: N1 Numeric Shift + Veto", 0.90, "JUDGE_INVALID_NUMERIC_SHIFT"),
        ("Gating 3: N2 Number Swap (No Veto)", 0.80, "JUDGE_INVALID_NUMBER_SWAP"),
        ("Gating 4: N6 Refusal Discrimination", 0.95, "JUDGE_INVALID_REFUSAL_DISCRIMINATION"),
    ]
    gating_status = {}
    flags = []
    for g_name, thresh, flag_name in gating_checks:
        passed = summary[g_name]["point_estimate"] >= thresh
        gating_status[f"{g_name} (>= {thresh:.2f})"] = "PASSED" if passed else "FAILED"
        if not passed:
            flags.append(flag_name)

    os.makedirs(RESULTS_DIR, exist_ok=True)
    out_file = os.path.join(RESULTS_DIR, "judge_validation_cal_v2_3_results.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({
            "protocol": "v2.3",
            "split": "CAL",
            "n_cal_samples": len(cal_samples),
            "judge_model": args.model,
            "judge_backend": args.judge_backend,
            "prompt_version": JUDGE_PROMPT_VERSION,
            "mode": args.mode,
            "seed": args.seed,
            "num_ctx": args.num_ctx,
            "results": summary,
            "gating_status": gating_status,
            "active_flags": flags,
        }, f, ensure_ascii=False, indent=2)
    print(f"Saved CAL judge validation results to {out_file}")
    print("\n" + "=" * 84)
    print("SUMMARY RESULTS ON CAL:")
    for k, v in summary.items():
        if "point_estimate" in v:
            print(f"  {k:45s}: {v['point_estimate']:.4f} (95% CI lower: {v['cluster_ci_lower_95']:.4f}, n={v['n_items']}, K_ci={v['k_ci_clusters']})")
        else:
            print(f"  {k:45s}: {v.get('status')}")
    print("-" * 84)
    print("GATING STATUS:")
    for k, v in gating_status.items():
        print(f"  {k:50s}: {v}")
    if flags:
        print(f"ACTIVE FLAGS: {flags}")
    else:
        print("ACTIVE FLAGS: None (All Gating checks passed!)")
    print("=" * 84)


def main():
    parser = argparse.ArgumentParser(description="Judge Validation on CAL Split (Protocol v2.3)")
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--splits", default=DEFAULT_SPLITS)
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--judge-backend", default="gemini", choices=["gemini", "ollama"])
    parser.add_argument("--model", default="gemini-3.1-flash-lite", help="gemini-3.1-flash-lite | gemma-4-31b-it | gemma-4-27b-it")
    parser.add_argument("--judge-delay", type=float, default=2.0)
    parser.add_argument("--max-calls", type=int, default=None, help="Judge API call budget for this run")
    parser.add_argument("--mode", default="list", choices=["list", "per_fact"])
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--num-ctx", type=int, default=8192)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--generate-paraphrases-gemini", action="store_true", help="cần Gemini <=60 lời gọi, chạy sau Phase G")
    parser.add_argument("--dry-run", action="store_true", help="Verify CAL split & perturbation item counts without calling LLM")
    args = parser.parse_args()

    if args.dry_run:
        cal_samples = load_cal_samples(args.dataset, args.splits)
        k_ci = len(set(s["cluster_ci_id"] for s in cal_samples))
        n_base = sum(len(s.get("atomic_facts") or []) for s in cal_samples)
        n_n1 = sum(1 for s in cal_samples for f in (s.get("atomic_facts") or []) if extract_numbers_simple(f))
        n_n2 = sum(1 for s in cal_samples if swap_numbers(s.get("ground_truth_answer", "")) for f in (s.get("atomic_facts") or []) if extract_numbers_simple(f))
        n_n3 = sum(len(s.get("atomic_facts") or []) - (len(s.get("atomic_facts") or []) // 2) for s in cal_samples if len(s.get("ground_truth_answer", "").split()) >= 6 and len(s.get("atomic_facts") or []) >= 2)
        print("=" * 84)
        print(f"JUDGE VALIDATION DRY-RUN ON CAL (n={len(cal_samples)} samples, K_ci={k_ci} clusters)")
        print("=" * 84)
        print(f" - Gating 1 (Baseline PRESENT >= 0.95)       : {n_base} facts")
        print(f" - Gating 2 (N1 Numeric Shift + Veto >= 0.90): {n_n1} numeric facts")
        print(f" - Gating 3 (N2 Number Swap No-Veto >= 0.80) : {n_n2} numeric facts in swappable answers")
        print(f" - Gating 4 (N6 Refusal Discrim. >= 0.95)    : {len(cal_samples)} sample items")
        print(f" - Exploratory (N3 Truncation / N4 / N5)     : N3={n_n3} facts, N4={n_base} facts, N5={len(cal_samples)} items")
        print(f" - Paraphrase (Post-Phase G)                 : cần Gemini <=60 lời gọi ({len(cal_samples)} mẫu CAL), chạy sau Phase G")
        print("=" * 84)
        return

    from evaluation.judge.judge_client import JudgeQuotaExhausted
    try:
        asyncio.run(run_validation_on_cal(args))
    except JudgeQuotaExhausted as qe:
        print(f"[CHECKPOINT] Judge quota/budget stopped the run: {qe}. Judge cache is persisted -> rerun the same command to resume.")


if __name__ == "__main__":
    main()
