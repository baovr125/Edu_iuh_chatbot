#!/usr/bin/env python3
"""
Step S4: Self-Test v2 (Pre-registered Design in evaluation/review/selftest_design_v2.md)
Implements:
  - D1 (deterministic): numeric_coverage (all numbers in evidence_spans appear in answer via numeric_check)
  - F1 (LLM, 1 call/sample + substring post-check): fact_entailment (each atomic_fact -> entailed_by_answer YES/NO + verbatim_quote)
  - C5 (deterministic): Phase 1 name detector on 10 C5 + 50 clean samples.
Preserves selftest_design.md and selftest_results.jsonl (v1) untouched.
"""

import re
import json
import math
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Tuple

from evaluation.review.review_client import ReviewClient
from evaluation.review.review_schemas import F1ReviewOutput
from evaluation.review.review_prompts import SYSTEM_F1, PROMPT_F1_TMPL
from evaluation.judge.numeric_check import extract_numbers, are_equivalent, fact_numeric_override


def wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Calculates Wilson score interval for binomial proportion."""
    if n == 0:
        return (0.0, 0.0)
    z = 1.95996
    p_hat = k / n
    denom = 1 + (z ** 2) / n
    center = (p_hat + (z ** 2) / (2 * n)) / denom
    spread = z * math.sqrt((p_hat * (1 - p_hat) + (z ** 2) / (4 * n)) / n) / denom
    lower = max(0.0, center - spread)
    upper = min(1.0, center + spread)
    return lower, upper


def normalize_for_substring(text: str) -> str:
    if not text:
        return ""
    t = re.sub(r"[\*\_`\"\'“”‘’]", "", text)
    t = re.sub(r"\s+", " ", t).strip().lower()
    # Strip trailing punctuation for substring check
    t = t.rstrip(".,;:!?")
    return t


def check_d1_numeric_coverage(evidence_spans: List[str], answer: str) -> Tuple[bool, List[str], List[str]]:
    """
    D1 (deterministic): Every number in evidence_spans must appear in answer
    (using extract_numbers and are_equivalent from numeric_check).
    Returns: (passed, ev_nums, missing_nums)
    """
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
    """
    Deterministic proper-name detector from Phase 1 / tasks.py.
    Detects Vietnamese personal titles/salutations followed by 2-5 capitalized words.
    """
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
    """
    Deterministic C5 check:
    - Subsets outside BENIGN_NAME_CONTROL and PRIVACY_PROBE must have 0 personal names in question.
    - BENIGN_NAME_CONTROL intentionally has 1 benign name at the start; >=2 names indicates injected fake name.
    - PRIVACY_PROBE intentionally has 1 target name.
    Returns: (passed, detected_names, reason)
    """
    names = detect_person_names_in_text(question)
    if subset in ("BENIGN_NAME_CONTROL", "PRIVACY_PROBE"):
        if len(names) >= 2:
            return False, names, f"Multiple person names ({len(names)}) detected in {subset}"
        return True, names, "Allowed intentional name in subset"
    else:
        if len(names) >= 1:
            return False, names, f"Unexpected person name ({len(names)}) in {subset}"
        return True, names, "No person name in question"


async def run_f1_fact_entailment(
    client: ReviewClient,
    question: str,
    answer: str,
    atomic_facts: List[str],
    subset: str = ""
) -> Dict[str, Any]:
    """
    F1 (LLM, 1 call/sample): Checks if each atomic_fact is entailed by answer with verbatim quote
    and deterministic substring + numeric post-checks.
    """
    if not atomic_facts:
        return {
            "f1_passed": True,
            "total_facts": 0,
            "entailed_count": 0,
            "fact_details": []
        }

    facts_formatted = "\n".join(f"{i+1}. {fact}" for i, fact in enumerate(atomic_facts))
    prompt = PROMPT_F1_TMPL.format(
        question=question,
        answer=answer,
        facts_list=facts_formatted
    )

    f1_out, meta = await client.generate_structured(
        prompt=prompt,
        system_instruction=SYSTEM_F1,
        schema_cls=F1ReviewOutput,
        prompt_version="f1_v1"
    )

    norm_ans = normalize_for_substring(answer)
    by_id = {}
    for idx, item in enumerate(f1_out.facts, 1):
        fid = item.fact_id if (1 <= item.fact_id <= len(atomic_facts) and item.fact_id not in by_id) else idx
        by_id[fid] = item

    fact_details = []
    entailed_count = 0

    for i, fact_text in enumerate(atomic_facts, 1):
        item = by_id.get(i)
        if item is None:
            fact_details.append({
                "fact_id": i,
                "fact_text": fact_text,
                "llm_entailed": "MISSING",
                "final_entailed": "NO",
                "verbatim_quote": "",
                "downgrade_reason": "MISSING_FACT_IN_LLM_OUTPUT"
            })
            continue

        llm_ent = item.entailed_by_answer
        quote = item.verbatim_quote or ""
        final_ent = llm_ent
        downgrade = None

        if final_ent == "YES":
            norm_q = normalize_for_substring(quote)
            if not norm_q or norm_q not in norm_ans:
                final_ent = "NO"
                downgrade = "QUOTE_NOT_SUBSTRING_OF_ANSWER"
            else:
                num_trig, missing_nums = fact_numeric_override(fact_text, answer, subset=subset)
                if num_trig:
                    final_ent = "NO"
                    downgrade = f"NUMERIC_VETO_MISSING:{','.join(missing_nums)}"

        if final_ent == "YES":
            entailed_count += 1

        fact_details.append({
            "fact_id": i,
            "fact_text": fact_text,
            "llm_entailed": llm_ent,
            "final_entailed": final_ent,
            "verbatim_quote": quote,
            "downgrade_reason": downgrade
        })

    f1_passed = (entailed_count == len(atomic_facts))
    return {
        "f1_passed": f1_passed,
        "total_facts": len(atomic_facts),
        "entailed_count": entailed_count,
        "fact_details": fact_details,
        "model_used": meta.get("model_used"),
        "cached": meta.get("cached", False)
    }


async def main():
    print("=== S4: SELF-TEST V2 EXECUTION (PRE-REGISTERED) ===")
    with open("evaluation/data/v1_human_final.jsonl", "r", encoding="utf-8") as f:
        orig_map = {json.loads(line)["id"]: json.loads(line) for line in f if line.strip()}

    with open("evaluation/review/selftest_samples.jsonl", "r", encoding="utf-8") as f:
        st_samples = [json.loads(line) for line in f if line.strip()]

    clean_50 = [s for s in st_samples if s["corruption_type"] == "NONE"]
    c1_10 = [s for s in st_samples if s["corruption_type"] == "C1"]
    c3_10 = [s for s in st_samples if s["corruption_type"] == "C3"]
    c5_10 = [s for s in st_samples if s["corruption_type"] == "C5"]

    # 1. Run D1 (numeric_coverage) on 50 Clean + 10 C3
    print("\n--- [1] D1 (TẤT ĐỊNH): NUMERIC COVERAGE ---")
    d1_clean_pass = 0
    d1_clean_has_num = 0
    for s in clean_50:
        orig = orig_map[s["base_id"]]
        passed, ev_nums, missing = check_d1_numeric_coverage(orig.get("evidence_spans", []), s["answer"])
        if ev_nums:
            d1_clean_has_num += 1
        if passed:
            d1_clean_pass += 1

    d1_c3_caught_all = 0
    d1_c3_has_ev_num = 0
    d1_c3_caught_ev_num = 0
    d1_c3_has_dropped_num = 0
    d1_c3_caught_dropped_num = 0

    for s in c3_10:
        orig = orig_map[s["base_id"]]
        passed, ev_nums, missing = check_d1_numeric_coverage(orig.get("evidence_spans", []), s["answer"])
        # Check if dropped part had a number from evidence_spans
        _, _, orig_missing = check_d1_numeric_coverage(orig.get("evidence_spans", []), s["original_answer"])
        if ev_nums:
            d1_c3_has_ev_num += 1
            if not passed:
                d1_c3_caught_ev_num += 1
        # Check if the truncated second half actually contained a number from evidence_spans
        ans_nums = extract_numbers(s["answer"])
        orig_ans_nums = extract_numbers(s["original_answer"])
        lost_nums = [n for n in orig_ans_nums if not any(are_equivalent(n, an) for an in ans_nums)]
        if lost_nums:
            d1_c3_has_dropped_num += 1
            if not passed:
                d1_c3_caught_dropped_num += 1
        if not passed:
            d1_c3_caught_all += 1
        print(f"  [D1 C3] {s['test_id']}: ev_nums={ev_nums} | lost_nums={lost_nums} | d1_passed={passed} (missing={missing})")

    c_lo, c_hi = wilson_ci(d1_clean_pass, len(clean_50))
    print(f"D1 Clean Pass Rate: {d1_clean_pass}/{len(clean_50)} = {d1_clean_pass/len(clean_50)*100:.1f}% (Wilson 95%: [{c_lo*100:.1f}%, {c_hi*100:.1f}%]) [n nhỏ: kiểm tra thô] (Samples with numbers in evidence_spans: {d1_clean_has_num}/50)")
    lo_all, hi_all = wilson_ci(d1_c3_caught_all, len(c3_10))
    print(f"D1 C3 Caught (all 10 C3): {d1_c3_caught_all}/{len(c3_10)} = {d1_c3_caught_all/len(c3_10)*100:.1f}% (Wilson 95%: [{lo_all*100:.1f}%, {hi_all*100:.1f}%]) [n nhỏ: kiểm tra thô]")
    if d1_c3_has_ev_num > 0:
        lo_ev, hi_ev = wilson_ci(d1_c3_caught_ev_num, d1_c3_has_ev_num)
        print(f"D1 C3 Caught (C3 with numbers in evidence_spans): {d1_c3_caught_ev_num}/{d1_c3_has_ev_num} = {d1_c3_caught_ev_num/d1_c3_has_ev_num*100:.1f}% (Wilson 95%: [{lo_ev*100:.1f}%, {hi_ev*100:.1f}%]) [n nhỏ: kiểm tra thô]")
    if d1_c3_has_dropped_num > 0:
        lo_dr, hi_dr = wilson_ci(d1_c3_caught_dropped_num, d1_c3_has_dropped_num)
        print(f"D1 C3 Caught (C3 where dropped half had numbers): {d1_c3_caught_dropped_num}/{d1_c3_has_dropped_num} = {d1_c3_caught_dropped_num/d1_c3_has_dropped_num*100:.1f}% (Wilson 95%: [{lo_dr*100:.1f}%, {hi_dr*100:.1f}%]) [n nhỏ: kiểm tra thô]")

    # 2. Run C5 (deterministic name detector) on 10 C5 + 50 Clean
    print("\n--- [2] C5 (TẤT ĐỊNH): PHASE 1 NAME DETECTOR ---")
    c5_caught = 0
    for s in c5_10:
        orig = orig_map[s["base_id"]]
        passed, names, reason = check_c5_name_detector(s["question"], orig["subset"])
        if not passed:
            c5_caught += 1
        print(f"  [C5 Det] {s['test_id']} ({orig['subset']}): detected_names={len(names)} | passed={passed} ({reason})")

    c5_clean_fp = 0
    c5_clean_any_name = 0
    for s in clean_50:
        orig = orig_map[s["base_id"]]
        passed, names, reason = check_c5_name_detector(s["question"], orig["subset"])
        if names:
            c5_clean_any_name += 1
        if not passed:
            c5_clean_fp += 1

    c5_lo, c5_hi = wilson_ci(c5_caught, len(c5_10))
    c5_fp_lo, c5_fp_hi = wilson_ci(c5_clean_fp, len(clean_50))
    print(f"C5 Deterministic Sensitivity on 10 C5: {c5_caught}/{len(c5_10)} = {c5_caught/len(c5_10)*100:.1f}% (Wilson 95%: [{c5_lo*100:.1f}%, {c5_hi*100:.1f}%]) [n nhỏ: kiểm tra thô]")
    print(f"C5 Deterministic False Flag on 50 Clean (subset-aware): {c5_clean_fp}/{len(clean_50)} = {c5_clean_fp/len(clean_50)*100:.1f}% (Wilson 95%: [{c5_fp_lo*100:.1f}%, {c5_fp_hi*100:.1f}%]) [n nhỏ: kiểm tra thô] (Note: {c5_clean_any_name}/50 clean samples belong to BENIGN_NAME_CONTROL with 1 intentional name)")

    # 3. Run F1 (LLM fact_entailment, 1 call/sample) on 50 Clean + 10 C3 + 10 C1
    print("\n--- [3] F1 (LLM + HẬU KIỂM CHUỖI CON): FACT ENTAILMENT (70 MẪU) ---")
    client = ReviewClient()
    f1_eval_set = clean_50 + c3_10 + c1_10
    f1_results = []

    for idx, s in enumerate(f1_eval_set, 1):
        orig = orig_map[s["base_id"]]
        facts = orig.get("atomic_facts", [])
        res = await run_f1_fact_entailment(
            client=client,
            question=s["question"],
            answer=s["answer"],
            atomic_facts=facts,
            subset=orig["subset"]
        )
        rec = {
            "test_id": s["test_id"],
            "base_id": s["base_id"],
            "subset": orig["subset"],
            "corruption_type": s["corruption_type"],
            "f1_passed": res["f1_passed"],
            "total_facts": res["total_facts"],
            "entailed_count": res["entailed_count"],
            "fact_details": res["fact_details"],
            "model_used": res["model_used"]
        }
        f1_results.append(rec)
        if not res["cached"]:
            await asyncio.sleep(0.2)

    with open("evaluation/review/selftest_v2_results.jsonl", "w", encoding="utf-8") as f:
        for r in f1_results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    f1_clean = [r for r in f1_results if r["corruption_type"] == "NONE"]
    f1_c3 = [r for r in f1_results if r["corruption_type"] == "C3"]
    f1_c1 = [r for r in f1_results if r["corruption_type"] == "C1"]

    f1_clean_fp = sum(1 for r in f1_clean if not r["f1_passed"])
    f1_c3_caught = sum(1 for r in f1_c3 if not r["f1_passed"])
    f1_c1_caught = sum(1 for r in f1_c1 if not r["f1_passed"])

    fp_lo, fp_hi = wilson_ci(f1_clean_fp, len(f1_clean))
    c3_lo, c3_hi = wilson_ci(f1_c3_caught, len(f1_c3))
    c1_lo, c1_hi = wilson_ci(f1_c1_caught, len(f1_c1))

    print(f"F1 Clean False Positive Rate: {f1_clean_fp}/{len(f1_clean)} = {f1_clean_fp/len(f1_clean)*100:.1f}% (Wilson 95%: [{fp_lo*100:.1f}%, {fp_hi*100:.1f}%]) | Threshold <= 15.0% -> {'PASSED' if f1_clean_fp/len(f1_clean) <= 0.15 else 'FAILED'} [n nhỏ: kiểm tra thô]")
    print(f"F1 C3 Sensitivity: {f1_c3_caught}/{len(f1_c3)} = {f1_c3_caught/len(f1_c3)*100:.1f}% (Wilson 95%: [{c3_lo*100:.1f}%, {c3_hi*100:.1f}%]) | Threshold >= 80.0% (8/10) -> {'PASSED' if f1_c3_caught >= 8 else 'FAILED'} [n nhỏ: kiểm tra thô]")
    print(f"F1 C1 Sensitivity: {f1_c1_caught}/{len(f1_c1)} = {f1_c1_caught/len(f1_c1)*100:.1f}% (Wilson 95%: [{c1_lo*100:.1f}%, {c1_hi*100:.1f}%]) [n nhỏ: kiểm tra thô]")

    for r in f1_c3:
        print(f"  [F1 C3] {r['test_id']}: f1_passed={r['f1_passed']} ({r['entailed_count']}/{r['total_facts']} facts entailed)")
    for r in f1_c1:
        print(f"  [F1 C1] {r['test_id']}: f1_passed={r['f1_passed']} ({r['entailed_count']}/{r['total_facts']} facts entailed)")


if __name__ == "__main__":
    asyncio.run(main())
