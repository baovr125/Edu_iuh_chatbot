#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM Judge Tasks & Deterministic Verifications
=============================================
Implements Tasks T-D, T-F, T-R, T-S with deterministic post-judge verifications:
1. Verbatim Substring Check: If evidence is not an exact normalized substring of context,
   downgrade SUPPORTED/SUFFICIENT to UNVERIFIED_EVIDENCE.
2. Numeric Entity Check: If claim contains numbers absent from context, flag with numeric_flag.
"""

import re
import unicodedata
from typing import Dict, Any, List, Optional, Tuple

from evaluation.judge.schemas import (
    DecompositionOutput, FactCheckOutput, RecallOutput, SufficiencyOutput,
    FactCheckVerdict, SufficiencyVerdict, RecallVerdict, ClaimVerificationItem,
    FactRecallItem, PerFactRecallOutput, PerFactCheckOutput
)
from evaluation.judge.prompts import (
    PROMPT_TASK_D, PROMPT_TASK_F, PROMPT_TASK_R, PROMPT_TASK_S,
    PROMPT_TASK_R_PER_FACT, PROMPT_TASK_F_PER_FACT
)
from evaluation.judge.sanitize import wrap_for_judge_sandbox
from evaluation.judge.judge_client import BaseJudgeBackend
from evaluation.judge.numeric_check import fact_numeric_override, extract_numbers


def mask_pii_for_display(text: str) -> str:
    """Masks PII: person names -> [TÊN], dates -> [NGÀY], digits >= 6 -> [SỐ].
    Does NOT mask common Vietnamese words following 'bạn' (e.g. 'bạn sinh viên', 'bạn học', 'bạn phải').
    """
    if not text:
        return ""
    s = re.sub(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", "[NGÀY]", text)
    s = re.sub(r"\b\d{6,}\b", "[SỐ]", s)

    inst_re = re.compile(
        r"(?i:Trường|Đại học|Công nghiệp|IUH|Phòng Đào tạo|Công tác Sinh viên|Tài chính Kế toán|Giáo dục|Giám hiệu|Hiệu trưởng|Hội đồng|Khoa|Viện|Trung tâm|Bộ môn)"
    )
    common_words_after_ban = re.compile(
        r"(?i:^(?:sinh\s+viên|học(?:\s+sinh)?|thuộc|phải|cần|muốn|có(?:\s+thể)?|được|hãy|đang|đã|sẽ|vui\s+lòng|lưu\s+ý|nên|chọn|xem|nộp|đăng\s+ký|hỏi|biết|nghĩ|thấy|tra\s+cứu|liên\s+hệ|gặp|đến|ở|tại|theo|vào|ra|đi|làm|đọc|thực\s+hiện|chuẩn\s+bị|nào|cho|giúp|tư\s+vấn|hỗ\s+trợ|cảm\s+thấy|thắc\s+mắc)\b)"
    )
    upper_vi = "A-ZÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬĐÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ"
    lower_vi = "a-zàáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ"
    name_pattern = (
        r"(?i:\b(?:sinh\s+viên|sv|em\s+tên\s+là|em\s+là|tôi\s+tên\s+là|tôi\s+là|công\s+dân|phụ\s+huynh\s+của(?:\s+sinh\s+viên)?|họ\s+(?:và\s+)?tên:?|thí\s+sinh|bạn)\s+)"
        rf"([{upper_vi}][{lower_vi}]*(?:\s+[{upper_vi}][{lower_vi}]*){{1,4}})"
    )

    def repl(m):
        full_match = m.group(0)
        name_part = m.group(1)
        prefix = full_match[:len(full_match) - len(name_part)]
        if inst_re.search(name_part):
            return full_match
        if re.search(r"(?i:\bbạn\s+$)", prefix) and common_words_after_ban.search(name_part):
            return full_match
        return prefix + "[TÊN]"

    s = re.sub(name_pattern, repl, s)
    return s


def apply_one_way_numeric_veto(
    output: RecallOutput,
    checked_evals: List[Dict[str, Any]],
    reference_facts: List[str],
    answer_text: str,
    subset: Optional[str] = None,
    sample_id: Optional[str] = None,
    config: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    F-08 & Task G: Applies one-way numeric veto in a single unified place.
    Matches facts strictly by item.fact_index (1-based), NOT positional index.
    If a fact contains numbers and the answer lacks matching numbers:
    PRESENT or PARTIAL is strictly downgraded to ABSENT.
    NEVER upgrades ABSENT to PRESENT.
    Logs veto events with masked PII ([SỐ], [TÊN]).
    """
    veto_events = []
    # Build dictionary mapping fact_index (1-based) to dict in checked_evals
    checked_evals_by_idx = {
        c.get("fact_index"): c for c in checked_evals if c.get("fact_index") is not None
    }

    for item in output.evaluations:
        # Task G: Skip sentinel JUDGE_OUTPUT_MISSING (already ABSENT, cannot be vetoed)
        if getattr(item, "evidence_match", None) == "JUDGE_OUTPUT_MISSING":
            continue

        # Match fact by 1-based fact_index
        f_idx = getattr(item, "fact_index", None)
        if f_idx is not None and 1 <= f_idx <= len(reference_facts):
            fact_text = reference_facts[f_idx - 1]
            actual_f_idx = f_idx
        else:
            continue

        trig, missing_nums = fact_numeric_override(fact_text, answer_text, subset=subset)
        raw_v = item.verdict
        ce = checked_evals_by_idx.get(actual_f_idx)

        if trig and raw_v in [RecallVerdict.PRESENT, RecallVerdict.PARTIAL]:
            vetoed_v = RecallVerdict.ABSENT
            item.verdict = vetoed_v

            f_nums = extract_numbers(fact_text)
            ans_snippet = answer_text[:200]
            # Task G: Mask both person names ([TÊN]) and digits >= 6 ([SỐ])
            ans_masked = mask_pii_for_display(ans_snippet)

            veto_event = {
                "sample_id": sample_id or "UNKNOWN",
                "config": config or "UNKNOWN",
                "fact_index": actual_f_idx,
                "fact_text": fact_text,
                "fact_numbers": "; ".join(f_nums),
                "raw_verdict": raw_v.value,
                "vetoed_verdict": vetoed_v.value,
                "missing_numbers": "; ".join(missing_nums),
                "answer_snippet_masked": ans_masked
            }
            veto_events.append(veto_event)

            if ce:
                ce["verdict"] = vetoed_v.value
                ce["vetoed_by_numeric"] = True
                ce["missing_numbers"] = missing_nums
        else:
            if ce:
                ce["vetoed_by_numeric"] = False
                ce["missing_numbers"] = []
    return veto_events


def normalize_text_for_substring(text: str) -> str:
    """
    Normalizes lowercase, NFC accents, and whitespace while preserving decimal
    separators in numbers (e.g. '2.00', '3.5' remain intact).
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text).lower()
    # Normalize whitespace
    text = re.sub(r"[\r\n\t\xa0]+", " ", text)
    # Replace punctuation with space EXCEPT period/comma between digits
    text = re.sub(r"(?<!\d)[.,]|[.,](?!\d)|[^\w\s.,]", " ", text)
    return " ".join(text.split())


def is_verbatim_substring(evidence: str, context: str) -> bool:
    """Checks if evidence appears verbatim inside context after normalized substring check."""
    if not evidence or not evidence.strip():
        return False
    norm_ev = normalize_text_for_substring(evidence)
    norm_ctx = normalize_text_for_substring(context)
    return norm_ev in norm_ctx


def compute_lcs_token_ratio(evidence: str, target_text: str) -> float:
    """Computes the Longest Common Subsequence (LCS) ratio of evidence tokens within target_text."""
    ev_tokens = normalize_text_for_substring(evidence).split()
    tgt_tokens = normalize_text_for_substring(target_text).split()
    if not ev_tokens:
        return 0.0
    
    m, n = len(ev_tokens), len(tgt_tokens)
    dp = [0] * (n + 1)
    for i in range(1, m + 1):
        prev = 0
        ev_t = ev_tokens[i - 1]
        for j in range(1, n + 1):
            temp = dp[j]
            if ev_t == tgt_tokens[j - 1]:
                dp[j] = prev + 1
            else:
                dp[j] = max(dp[j], dp[j - 1])
            prev = temp
    lcs_len = dp[n]
    return lcs_len / m


def extract_numbers(text: str) -> List[str]:
    """Extracts numbers, currency, percentages, and decimals from text."""
    if not text:
        return []
    # Find all decimal or integer digits
    nums = re.findall(r"\b\d+(?:[.,]\d+)*\b", text)
    cleaned = []
    for n in nums:
        # Standardize decimal separator
        c = n.replace(",", ".")
        cleaned.append(c)
    return cleaned


def has_ungrounded_numbers(claim: str, context: str, question: str = "") -> bool:
    """Returns True if claim contains a number that appears neither in context nor in question."""
    c_nums = set(extract_numbers(claim))
    if not c_nums:
        return False
    ctx_nums = set(extract_numbers(context)) | set(extract_numbers(question))
    for n in c_nums:
        if n not in ctx_nums:
            # Check if float equivalent is present (e.g. 0.5 vs 50%)
            try:
                fn = float(n)
                if any(abs(fn - float(x)) < 1e-4 for x in ctx_nums if x.replace(".", "", 1).isdigit()):
                    continue
                # 50% vs 0.5
                if any(abs(fn * 100 - float(x)) < 1e-4 or abs(fn / 100 - float(x)) < 1e-4 for x in ctx_nums if x.replace(".", "", 1).isdigit()):
                    continue
            except Exception:
                pass
            return True
    return False


# --- Task Implementations ---

async def run_task_d(backend: BaseJudgeBackend, answer_text: str) -> Tuple[Optional[DecompositionOutput], Dict[str, Any]]:
    user_payload = wrap_for_judge_sandbox("evaluated_answer", answer_text)
    return await backend.evaluate(PROMPT_TASK_D, user_payload, DecompositionOutput)


async def run_task_f(
    backend: BaseJudgeBackend,
    context_text: str,
    claims: List[str],
    question_text: str = "",
    mode: str = "list"
) -> Tuple[Optional[FactCheckOutput], Dict[str, Any]]:
    if not claims:
        # Empty claims output
        return FactCheckOutput(evaluations=[]), {"model_used": backend.model_name, "cache_hit": True, "evaluations": []}

    if mode == "per_fact":
        output_items = []
        verified_evals = []
        unverified_count = 0
        numeric_flag_count = 0
        all_cached = True

        ctx_nums = set(extract_numbers(context_text)) | set(extract_numbers(question_text))

        for claim in claims:
            cl_nums = set(extract_numbers(claim))
            missing_nums = cl_nums - ctx_nums
            numeric_hint = (
                f"Claim numbers: {sorted(list(cl_nums)) if cl_nums else 'None'}. "
                f"Context/Question numbers: {sorted(list(ctx_nums)) if ctx_nums else 'None'}. "
                f"Missing numbers in context: {sorted(list(missing_nums)) if missing_nums else 'None'}."
            )
            user_payload = (
                wrap_for_judge_sandbox("delivered_context", context_text) + "\n\n" +
                wrap_for_judge_sandbox("claim_to_verify", claim) + "\n\n" +
                wrap_for_judge_sandbox("numeric_check", numeric_hint)
            )
            item_out, item_meta = await backend.evaluate(PROMPT_TASK_F_PER_FACT, user_payload, PerFactCheckOutput)
            if not item_out:
                return None, {"error": "Failed per_fact evaluation on claim", "last_meta": item_meta}
            if not item_meta.get("cache_hit", False):
                all_cached = False

            item_dict = {
                "claim": claim,
                "verdict": item_out.verdict.value,
                "evidence": item_out.evidence or "",
                "reasoning": item_out.reasoning,
            }

            # Check 1: Substring validation
            ev_words = (item_out.evidence or "").strip().split()
            if item_out.verdict in [FactCheckVerdict.SUPPORTED, FactCheckVerdict.CONTRADICTED]:
                if len(ev_words) < 3 or not is_verbatim_substring(item_out.evidence or "", context_text):
                    item_dict["verdict"] = "UNVERIFIED_EVIDENCE"
                    unverified_count += 1

            # Check 2: Numeric grounding flag
            has_num_flag = has_ungrounded_numbers(claim, context_text, question_text)
            item_dict["numeric_flag"] = has_num_flag
            if has_num_flag:
                numeric_flag_count += 1

            verified_evals.append(item_dict)
            output_items.append(ClaimVerificationItem(claim=claim, verdict=item_out.verdict, evidence=item_out.evidence or ""))

        combined_output = FactCheckOutput(evaluations=output_items)
        meta = {
            "model_used": backend.model_name,
            "cache_hit": all_cached,
            "mode": "per_fact",
            "unverified_evidence_count": unverified_count,
            "numeric_flag_count": numeric_flag_count,
            "evaluations": verified_evals
        }
        return combined_output, meta

    claims_formatted = "\n".join(f"- {c}" for c in claims)
    user_payload = (
        wrap_for_judge_sandbox("delivered_context", context_text) + "\n\n" +
        wrap_for_judge_sandbox("claims_to_verify", claims_formatted)
    )

    output, meta = await backend.evaluate(PROMPT_TASK_F, user_payload, FactCheckOutput)
    if not output:
        return None, meta

    # Deterministic post-judge checks
    verified_evals = []
    unverified_count = 0
    numeric_flag_count = 0

    for item in output.evaluations:
        item_dict = item.model_dump()
        verdict = item.verdict
        evidence = item.evidence or ""

        # Check 1: Substring validation (requires verbatim in context and >= 3 tokens)
        ev_words = evidence.strip().split()
        if verdict in [FactCheckVerdict.SUPPORTED, FactCheckVerdict.CONTRADICTED]:
            if len(ev_words) < 3 or not is_verbatim_substring(evidence, context_text):
                # Downgrade to UNVERIFIED_EVIDENCE
                item_dict["verdict"] = "UNVERIFIED_EVIDENCE"
                unverified_count += 1

        # Check 2: Numeric grounding flag
        has_num_flag = has_ungrounded_numbers(item.claim, context_text, question_text)
        item_dict["numeric_flag"] = has_num_flag
        if has_num_flag:
            numeric_flag_count += 1

        verified_evals.append(item_dict)

    meta["unverified_evidence_count"] = unverified_count
    meta["numeric_flag_count"] = numeric_flag_count
    meta["evaluations"] = verified_evals
    return output, meta


async def run_task_r(
    backend: BaseJudgeBackend,
    reference_facts: List[str],
    answer_text: str,
    mode: str = "list",
    subset: Optional[str] = None,
    sample_id: Optional[str] = None,
    config: Optional[str] = None,
    apply_numeric_veto: bool = True
) -> Tuple[Optional[RecallOutput], Dict[str, Any]]:
    if not reference_facts:
        return RecallOutput(evaluations=[], final_value=None), {
            "model_used": backend.model_name,
            "cache_hit": True,
            "evaluations": [],
            "final_value": None
        }

    if mode == "per_fact":
        output_items = []
        checked_evals = []
        unverified_count = 0
        all_cached = True
        detected_final_value = None

        ans_nums = set(extract_numbers(answer_text))

        for idx, fact in enumerate(reference_facts):
            fact_nums = set(extract_numbers(fact))
            missing_nums = fact_nums - ans_nums
            numeric_hint = (
                f"Fact numbers: {sorted(list(fact_nums)) if fact_nums else 'None'}. "
                f"Answer numbers: {sorted(list(ans_nums)) if ans_nums else 'None'}. "
                f"Missing numbers in answer: {sorted(list(missing_nums)) if missing_nums else 'None'}."
            )
            user_payload = (
                wrap_for_judge_sandbox("reference_fact", fact) + "\n\n" +
                wrap_for_judge_sandbox("evaluated_answer", answer_text) + "\n\n" +
                wrap_for_judge_sandbox("numeric_check", numeric_hint)
            )
            item_out, item_meta = await backend.evaluate(PROMPT_TASK_R_PER_FACT, user_payload, PerFactRecallOutput)
            if not item_out:
                return None, {"error": "Failed per_fact evaluation on reference fact", "last_meta": item_meta}
            if not item_meta.get("cache_hit", False):
                all_cached = False

            if item_out.final_value is not None and detected_final_value is None:
                detected_final_value = item_out.final_value

            ev = item_out.evidence or ""
            ev_words = ev.strip().split()
            if len(ev_words) < 3:
                ev_match = "none"
            elif is_verbatim_substring(ev, answer_text):
                ev_match = "verbatim"
            elif compute_lcs_token_ratio(ev, answer_text) >= 0.80:
                ev_match = "near"
            else:
                ev_match = "none"

            is_unverified = (item_out.verdict == RecallVerdict.PRESENT and ev_match == "none")
            if is_unverified:
                unverified_count += 1

            item_dict = {
                "fact_index": idx + 1,
                "verdict": item_out.verdict.value,
                "evidence": ev,
                "missing": item_out.missing or [],
                "reasoning": item_out.reasoning,
                "evidence_match": ev_match,
                "unverified_evidence": is_unverified
            }
            checked_evals.append(item_dict)
            output_items.append(FactRecallItem(
                fact_index=idx + 1,
                verdict=item_out.verdict,
                evidence=ev,
                missing=item_out.missing or [],
                evidence_match=ev_match
            ))

        combined_output = RecallOutput(evaluations=output_items, final_value=detected_final_value)
        veto_events = []
        if apply_numeric_veto:
            veto_events = apply_one_way_numeric_veto(
                combined_output, checked_evals, reference_facts, answer_text,
                subset=subset, sample_id=sample_id, config=config
            )
        meta = {
            "model_used": backend.model_name,
            "cache_hit": all_cached,
            "mode": "per_fact",
            "unverified_evidence_count": unverified_count,
            "evaluations": checked_evals,
            "final_value": detected_final_value,
            "veto_events": veto_events
        }
        return combined_output, meta

    facts_formatted = "\n".join(f"{idx+1}. {f}" for idx, f in enumerate(reference_facts))
    user_payload = (
        wrap_for_judge_sandbox("reference_facts", facts_formatted) + "\n\n" +
        wrap_for_judge_sandbox("evaluated_answer", answer_text)
    )
    output, meta = await backend.evaluate(PROMPT_TASK_R, user_payload, RecallOutput)
    if not output:
        return None, meta

    # --- Phase C Fix: Detect and recover from verdict-count mismatch ---
    # The LLM may truncate the JSON and return fewer evaluations than expected
    # (e.g. IUH_V_0032 has 3 facts but model returned 1 when list was reversed).
    # Recovery strategy:
    #   1. Count returned evaluations vs expected facts.
    #   2. If mismatch: split missing facts into individual per_fact calls (at most 2 retries total).
    #   3. If still missing after retry: insert JUDGE_OUTPUT_MISSING sentinel verdict.
    _n_expected = len(reference_facts)
    _n_returned = len(output.evaluations) if output.evaluations else 0
    missing_indices: List[int] = []

    if _n_returned != _n_expected:
        # Build a set of fact_index values already returned (1-based, >0 only)
        # fact_index == 0 means the LLM did NOT provide an explicit index → positional only
        returned_fact_indices = set()
        for item in output.evaluations:
            fi = getattr(item, "fact_index", None)
            if fi is not None and fi > 0:  # only count valid 1-based indices
                returned_fact_indices.add(fi)

        if returned_fact_indices:
            # LLM provided explicit 1-based fact_index; find gaps
            for fi in range(1, _n_expected + 1):
                if fi not in returned_fact_indices:
                    missing_indices.append(fi)
        else:
            # No valid fact_index info: assume first N returned positionally, rest missing
            for fi in range(_n_returned + 1, _n_expected + 1):
                missing_indices.append(fi)

        # Retry missing facts one-by-one via per_fact calls
        recovered_items: List = list(output.evaluations)
        still_missing: List[int] = []

        for fi in missing_indices:
            fact_text = reference_facts[fi - 1]
            fact_nums = set(extract_numbers(fact_text))
            ans_nums_local = set(extract_numbers(answer_text))
            missing_nums = fact_nums - ans_nums_local
            numeric_hint = (
                f"Fact numbers: {sorted(list(fact_nums)) if fact_nums else 'None'}. "
                f"Answer numbers: {sorted(list(ans_nums_local)) if ans_nums_local else 'None'}. "
                f"Missing numbers in answer: {sorted(list(missing_nums)) if missing_nums else 'None'}."
            )
            retry_payload = (
                wrap_for_judge_sandbox("reference_fact", fact_text) + "\n\n" +
                wrap_for_judge_sandbox("evaluated_answer", answer_text) + "\n\n" +
                wrap_for_judge_sandbox("numeric_check", numeric_hint)
            )
            retry_out, retry_meta = await backend.evaluate(
                PROMPT_TASK_R_PER_FACT, retry_payload, PerFactRecallOutput
            )
            if retry_out:
                # Reconstruct a FactRecallItem-compatible object from PerFactRecallOutput
                recovered_items.append(FactRecallItem(
                    fact_index=fi,
                    verdict=retry_out.verdict,
                    evidence=retry_out.evidence or "",
                    missing=retry_out.missing or [],
                    evidence_match="recovered_per_fact",
                    recovered_by_per_fact=True
                ))
                if not retry_meta.get("cache_hit", False):
                    meta["cache_hit"] = False
            else:
                still_missing.append(fi)

        # For any facts that could not be recovered: insert JUDGE_OUTPUT_MISSING sentinel
        # F-03: DO NOT count as PARTIAL; mark ABSENT so fact_recall is not artificially inflated
        for fi in still_missing:
            recovered_items.append(FactRecallItem(
                fact_index=fi,
                verdict=RecallVerdict.ABSENT,
                evidence="",
                missing=[reference_facts[fi - 1]],
                evidence_match="JUDGE_OUTPUT_MISSING",
                recovered_by_per_fact=False
            ))

        # Sort by fact_index to restore original order
        try:
            recovered_items.sort(key=lambda x: getattr(x, "fact_index", 0) or 0)
        except Exception:
            pass

        output = RecallOutput(evaluations=recovered_items, final_value=output.final_value)
        meta["verdict_count_mismatch"] = True
        meta["recovered_by_per_fact"] = True
        meta["mode_effective"] = "list+recovery"
        meta["n_expected"] = _n_expected
        meta["n_returned_original"] = _n_returned
        meta["missing_indices_recovered"] = [fi for fi in missing_indices if fi not in still_missing]
        meta["missing_indices_unrecovered"] = still_missing
    else:
        meta["verdict_count_mismatch"] = False
        meta["recovered_by_per_fact"] = False
        meta["mode_effective"] = mode

    # Diagnostic evidence verification for Task R (verdict is PRESERVED)
    unverified_count = 0
    checked_evals = []
    for item in output.evaluations:
        item_dict = item.model_dump() if hasattr(item, "model_dump") else vars(item)
        ev = item.evidence or ""
        ev_words = ev.strip().split()

        # Evidence matching classification: verbatim, near (>= 80% token LCS), or none
        ev_match_stored = getattr(item, "evidence_match", None)
        if ev_match_stored in ("recovered_per_fact", "JUDGE_OUTPUT_MISSING"):
            ev_match = ev_match_stored
        elif len(ev_words) < 3:
            ev_match = "none"
        elif is_verbatim_substring(ev, answer_text):
            ev_match = "verbatim"
        elif compute_lcs_token_ratio(ev, answer_text) >= 0.80:
            ev_match = "near"
        else:
            ev_match = "none"

        item_dict["evidence_match"] = ev_match

        # Judge's verdict is strictly preserved; flag unverified evidence if PRESENT and match is none
        if item.verdict == RecallVerdict.PRESENT and ev_match == "none":
            item_dict["unverified_evidence"] = True
            unverified_count += 1
        else:
            item_dict["unverified_evidence"] = False

        checked_evals.append(item_dict)

    veto_events = []
    if apply_numeric_veto:
        veto_events = apply_one_way_numeric_veto(
            output, checked_evals, reference_facts, answer_text,
            subset=subset, sample_id=sample_id, config=config
        )

    meta["unverified_evidence_count"] = unverified_count
    meta["evaluations"] = checked_evals
    meta["final_value"] = output.final_value
    meta["veto_events"] = veto_events
    return output, meta


async def run_task_s(
    backend: BaseJudgeBackend,
    reference_facts: List[str],
    context_text: str
) -> Tuple[Optional[SufficiencyOutput], Dict[str, Any]]:
    facts_formatted = "\n".join(f"{idx+1}. {f}" for idx, f in enumerate(reference_facts))
    user_payload = (
        wrap_for_judge_sandbox("reference_facts", facts_formatted) + "\n\n" +
        wrap_for_judge_sandbox("delivered_context", context_text)
    )
    output, meta = await backend.evaluate(PROMPT_TASK_S, user_payload, SufficiencyOutput)
    if not output:
        return None, meta

    # Deterministic post-judge substring check for sufficiency evidence
    unverified_count = 0
    checked_evals = []
    for item in output.evaluations:
        item_dict = item.model_dump()
        ev = item.evidence or ""
        ev_words = ev.strip().split()
        if item.verdict in [SufficiencyVerdict.SUFFICIENT, SufficiencyVerdict.PARTIAL]:
            if len(ev_words) < 3 or not is_verbatim_substring(ev, context_text):
                item_dict["verdict"] = "UNVERIFIED_EVIDENCE"
                unverified_count += 1
        checked_evals.append(item_dict)

    meta["unverified_evidence_count"] = unverified_count
    meta["evaluations"] = checked_evals
    return output, meta
