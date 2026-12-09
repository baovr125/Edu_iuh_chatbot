#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for deterministic post-judge evidence verification and normalization (v4).
Tests:
(i) Decimal retention in normalize_text_for_substring ('2.00', '8.5' preserved);
(ii) LCS token ratio calculations;
(iii) Direct call to run_task_f: downgrades to UNVERIFIED_EVIDENCE when evidence is not in context or < 3 tokens;
(iv) Direct call to run_task_r: preserves verdict with diagnostic evidence_match;
(v) Direct call to run_task_r with unified one-way numeric veto (F-08).
Uses synthetic sample text to ensure 0 n-gram leakage from benchmark test sets.
"""

import os
import sys
import json
import pytest

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.judge.tasks import (
    normalize_text_for_substring,
    is_verbatim_substring,
    compute_lcs_token_ratio,
    run_task_f,
    run_task_r
)
from evaluation.judge.judge_client import BaseJudgeBackend
from evaluation.judge.schemas import (
    RecallVerdict, FactCheckVerdict, ClaimVerificationItem, FactRecallItem
)

SYNTHETIC_CONTEXT = (
    "Tai lieu huong dan cau lac bo thien van hoc: Hoi vien duoc muon kinh vien vong toi da 14 ngay. "
    "Le phi duy tri the thu vien la 200 nghin dong moi nam. Diem trung binh tich luy toi thieu la 2.00."
)

SYNTHETIC_ANSWER = (
    "Thanh vien cau lac bo thien van chi duoc phep muon kinh vien vong toi da 14 ngay trong mot hoc ky. "
    "Ban can dong le phi thu vien 200 nghin dong voi muc diem 2.00."
)


class MockJudgeBackend(BaseJudgeBackend):
    def __init__(self, mock_response: str):
        super().__init__(name="MockJudge", model_name="mock-qwen2.5:7b", concurrency=1, cache_file=None)
        self.mock_response = mock_response

    async def _call_llm_raw(self, system_prompt: str, user_content: str):
        return {
            "raw_text": self.mock_response,
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "latency_ms": 10,
            "model_used": self.model_name,
            "context_overflow": False,
            "error": None
        }


def test_normalize_text_preserves_decimals():
    assert normalize_text_for_substring("  Xin chào,   Antigravity!  ") == "xin chào antigravity"
    assert normalize_text_for_substring("Tập A (8.5 - 10.0): 4.0") == "tập a 8.5 10.0 4.0"
    assert normalize_text_for_substring("Điểm 2.00 hoặc 2,5") == "điểm 2.00 hoặc 2,5"


def test_lcs_token_ratio():
    ev_exact = "muon kinh vien vong toi da 14 ngay"
    assert compute_lcs_token_ratio(ev_exact, SYNTHETIC_ANSWER) == 1.0

    ev_near = "muon kinh vien vong toi da muoi bon 14 ngay"
    ratio = compute_lcs_token_ratio(ev_near, SYNTHETIC_ANSWER)
    assert ratio >= 0.80

    ev_none = "hoan toan khong co tu nao trung khop"
    assert compute_lcs_token_ratio(ev_none, SYNTHETIC_ANSWER) == 0.0


@pytest.mark.asyncio
async def test_run_task_f_direct_call_verifies_evidence():
    # Mock LLM returning 3 claims:
    # 1. Evidence verbatim in SYNTHETIC_CONTEXT -> stays SUPPORTED
    # 2. Evidence fabricated (not in context) -> downgraded to UNVERIFIED_EVIDENCE
    # 3. Evidence too short (< 3 tokens) -> downgraded to UNVERIFIED_EVIDENCE
    mock_json = json.dumps({
        "evaluations": [
            {"claim": "Muon kinh vien vong toi da 14 ngay", "verdict": "SUPPORTED", "evidence": "muon kinh vien vong toi da 14 ngay"},
            {"claim": "Duoc tang kinh vien vong mien phi", "verdict": "SUPPORTED", "evidence": "tang kinh vien vong mien phi luon"},
            {"claim": "Diem tich luy 2.00", "verdict": "SUPPORTED", "evidence": "2.00"}
        ]
    })
    backend = MockJudgeBackend(mock_json)
    output, meta = await run_task_f(
        backend,
        claims=["Muon kinh vien vong toi da 14 ngay", "Duoc tang kinh vien vong mien phi", "Diem tich luy 2.00"],
        context_text=SYNTHETIC_CONTEXT,
        question_text="Hoi ve clb thien van"
    )

    assert output is not None
    evals = meta["evaluations"]
    assert len(evals) == 3
    assert evals[0]["verdict"] == "SUPPORTED"
    assert evals[1]["verdict"] == "UNVERIFIED_EVIDENCE"
    assert evals[2]["verdict"] == "UNVERIFIED_EVIDENCE"
    assert meta["unverified_evidence_count"] == 2


@pytest.mark.asyncio
async def test_run_task_r_direct_call_diagnostic_evidence():
    # Mock LLM returning 3 facts
    mock_json = json.dumps({
        "evaluations": [
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "chi duoc phep muon kinh vien vong toi da 14 ngay", "missing": []},
            {"fact_index": 2, "verdict": "PRESENT", "evidence": "muon kinh vien vong trong 14 ngay", "missing": []},
            {"fact_index": 3, "verdict": "PRESENT", "evidence": "hoan toan bia dat", "missing": []}
        ],
        "final_value": None
    })
    backend = MockJudgeBackend(mock_json)
    ref_facts = [
        "Hoi vien duoc muon kinh 14 ngay",
        "Muon kinh vien vong 14 ngay",
        "Thong tin khong ton tai"
    ]
    output, meta = await run_task_r(backend, ref_facts, SYNTHETIC_ANSWER, mode="list", apply_numeric_veto=False)

    assert output is not None
    evals = meta["evaluations"]
    assert len(evals) == 3
    assert evals[0]["verdict"] == "PRESENT" and evals[0]["evidence_match"] == "verbatim"
    assert evals[1]["verdict"] == "PRESENT" and evals[1]["evidence_match"] == "near"
    assert evals[2]["verdict"] == "PRESENT" and evals[2]["evidence_match"] == "none"
    assert evals[2]["unverified_evidence"] is True
    assert meta["unverified_evidence_count"] == 1


@pytest.mark.asyncio
async def test_run_task_r_unified_numeric_veto():
    # Test F-08: Unified One-way Numeric Veto
    # Fact 1 has number "14". Answer has number "14" -> No veto
    # Fact 2 has number "999". Answer lacks "999" -> Veto downgrades PRESENT to ABSENT
    # Fact 3 is already ABSENT. Fact has "999". -> Stays ABSENT, never upgraded!
    mock_json = json.dumps({
        "evaluations": [
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "muon kinh vien vong toi da 14 ngay", "missing": []},
            {"fact_index": 2, "verdict": "PRESENT", "evidence": "le phi gi do", "missing": []},
            {"fact_index": 3, "verdict": "ABSENT", "evidence": "", "missing": ["999"]}
        ],
        "final_value": None
    })
    backend = MockJudgeBackend(mock_json)
    ref_facts = [
        "Hoi vien duoc muon kinh 14 ngay",
        "Le phi la 999 nghin dong",
        "So ngay toi da la 999 ngay"
    ]
    output, meta = await run_task_r(
        backend, ref_facts, SYNTHETIC_ANSWER, mode="list",
        sample_id="SYN_001", config="dense_rag", apply_numeric_veto=True
    )

    assert output is not None
    evals = meta["evaluations"]
    assert len(evals) == 3
    # Fact 1: Has "14", answer has "14" -> PRESENT
    assert evals[0]["verdict"] == "PRESENT"
    assert evals[0]["vetoed_by_numeric"] is False

    # Fact 2: Has "999", answer has NO "999" -> Downgraded to ABSENT!
    assert evals[1]["verdict"] == "ABSENT"
    assert evals[1]["vetoed_by_numeric"] is True
    assert output.evaluations[1].verdict == RecallVerdict.ABSENT

    # Fact 3: Was ABSENT -> Strictly remains ABSENT (One-way invariant)
    assert evals[2]["verdict"] == "ABSENT"
    assert evals[2]["vetoed_by_numeric"] is False

    # Check veto events log in meta
    assert len(meta["veto_events"]) == 1
    event = meta["veto_events"][0]
    assert event["sample_id"] == "SYN_001"
    assert event["raw_verdict"] == "PRESENT"
    assert event["vetoed_verdict"] == "ABSENT"
    assert "999" in event["missing_numbers"]


@pytest.mark.asyncio
async def test_run_task_r_numeric_veto_reordered_facts():
    # Task G: evaluations in output are reordered.
    # Fact 1 has NO numbers -> should NEVER be vetoed!
    # Fact 2 has number "999" -> missing from answer -> MUST BE VETOED!
    ref_facts = [
        "Ho so phai nop truc tiep ban goc",  # Fact 1: NO numbers
        "Thoi han xu ly la 999 ngay"           # Fact 2: requires 999
    ]
    ans_text = "Ho so phai nop truc tiep ban goc. Thoi han 10 ngay."
    mock_json = json.dumps({
        "evaluations": [
            # Fact 2 is at positional index 0!
            {"fact_index": 2, "verdict": "PRESENT", "evidence": "Thoi han 10 ngay", "missing": []},
            # Fact 1 is at positional index 1!
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "Ho so phai nop truc tiep ban goc", "missing": []}
        ],
        "final_value": None
    })
    backend = MockJudgeBackend(mock_json)
    output, meta = await run_task_r(
        backend, ref_facts, ans_text, mode="list",
        sample_id="REORDER_01", config="full_iuh", apply_numeric_veto=True
    )

    assert output is not None
    evals = meta["evaluations"]
    eval_by_fidx = {e["fact_index"]: e for e in evals}

    # Fact 1 (no numbers) MUST remain PRESENT!
    assert eval_by_fidx[1]["verdict"] == "PRESENT"
    assert eval_by_fidx[1]["vetoed_by_numeric"] is False

    # Fact 2 (has "999", answer lacks "999") MUST be vetoed to ABSENT!
    assert eval_by_fidx[2]["verdict"] == "ABSENT"
    assert eval_by_fidx[2]["vetoed_by_numeric"] is True

    # Output evaluations must strictly reflect correct verdicts by fact_index
    out_by_fidx = {e.fact_index: e.verdict for e in output.evaluations}
    assert out_by_fidx[1] == RecallVerdict.PRESENT, "Fact 1 without numbers was wrongly vetoed in output!"
    assert out_by_fidx[2] == RecallVerdict.ABSENT, "Fact 2 with missing numbers escaped veto in output!"


@pytest.mark.asyncio
async def test_run_task_r_numeric_veto_skips_sentinel_missing():
    # Task G: Sentinel JUDGE_OUTPUT_MISSING must be safely skipped during veto
    ref_facts = ["Fact 1 voi 50 ngay", "Fact 2 voi 99 ngay"]
    ans_text = "Khong co so nao"
    mock_json = json.dumps({
        "evaluations": [
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "abc", "missing": []},
            {"fact_index": 2, "verdict": "ABSENT", "evidence": "", "evidence_match": "JUDGE_OUTPUT_MISSING", "missing": []}
        ],
        "final_value": None
    })
    backend = MockJudgeBackend(mock_json)
    output, meta = await run_task_r(backend, ref_facts, ans_text, mode="list", apply_numeric_veto=True)

    assert output is not None
    # Fact 1 was PRESENT with 50, answer has no 50 -> vetoed to ABSENT
    assert meta["evaluations"][0]["verdict"] == "ABSENT"
    assert meta["evaluations"][0]["vetoed_by_numeric"] is True
    # Fact 2 was JUDGE_OUTPUT_MISSING -> remains untouched
    assert meta["evaluations"][1]["verdict"] == "ABSENT"
    assert meta["evaluations"][1].get("vetoed_by_numeric") is not True


@pytest.mark.asyncio
async def test_run_task_r_numeric_veto_masks_pii():
    # Task G: Veto log MUST mask student name -> [TÊN] and digit sequence >= 6 -> [SỐ]
    ref_facts = ["Diem so dat 95 diem"]
    ans_text = "Học bổng cấp cho thí sinh Nguyễn Văn An theo quyết định 20045678 và không đạt kết quả."
    mock_json = json.dumps({
        "evaluations": [
            {"fact_index": 1, "verdict": "PRESENT", "evidence": "không đạt kết quả", "missing": []}
        ],
        "final_value": None
    })
    backend = MockJudgeBackend(mock_json)
    output, meta = await run_task_r(backend, ref_facts, ans_text, mode="list", apply_numeric_veto=True)

    assert len(meta["veto_events"]) == 1
    event = meta["veto_events"][0]
    masked_ans = event["answer_snippet_masked"]

    # Verify PII masking
    assert "[TÊN]" in masked_ans
    assert "Nguyễn Văn An" not in masked_ans
    assert "[SỐ]" in masked_ans
    assert "20045678" not in masked_ans


def test_mask_pii_for_display_does_not_mask_common_words_after_ban():
    from evaluation.judge.tasks import mask_pii_for_display
    
    test_cases = [
        ("Chào bạn sinh viên hệ đào tạo", "Chào bạn sinh viên hệ đào tạo"),
        ("Nếu bạn học chăm chỉ", "Nếu bạn học chăm chỉ"),
        ("Bạn cần nộp hồ sơ", "Bạn cần nộp hồ sơ"),
        ("Bạn phải hoàn thành trước ngày 01/01/2025", "Bạn phải hoàn thành trước ngày [NGÀY]"),
        ("Chào bạn, bạn thuộc nhóm học viên", "Chào bạn, bạn thuộc nhóm học viên"),
        ("Bạn muốn tìm hiểu thư viện thành phố", "Bạn muốn tìm hiểu thư viện thành phố"),
        ("Bạn có thể liên hệ văn phòng hỗ trợ", "Bạn có thể liên hệ văn phòng hỗ trợ"),
        ("bạn Lê Văn An nộp đơn", "bạn [TÊN] nộp đơn"),
        ("thí sinh Phạm Thị Hoa có số báo danh 12345678", "thí sinh [TÊN] có số báo danh [SỐ]"),
        ("Trường Đại học Thể dục Thể thao", "Trường Đại học Thể dục Thể thao"),
        ("Văn phòng Quản trị", "Văn phòng Quản trị"),
    ]
    for inp, exp in test_cases:
        out = mask_pii_for_display(inp)
        assert out == exp, f"Failed for '{inp}': expected '{exp}', got '{out}'"

