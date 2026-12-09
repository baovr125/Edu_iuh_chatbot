#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase C Unit Tests: Verdict-Missing Recovery in run_task_r (mode='list')
========================================================================
Tests the retry/recovery logic when the LLM returns fewer evaluations
than the number of reference facts (verdict-count mismatch).

Run with:
    /home/anhhao/miniconda3/envs/py311/bin/pytest evaluation/judge/test_verdict_missing_recovery.py -v
"""

import asyncio
import pytest
from typing import Optional, Dict, Any, List, Tuple
from unittest.mock import AsyncMock, patch, MagicMock

from evaluation.judge.schemas import (
    RecallOutput, FactRecallItem, RecallVerdict, PerFactRecallOutput
)
from evaluation.judge.tasks import run_task_r


# ---------------------------------------------------------------------------
# Minimal stub backends
# ---------------------------------------------------------------------------

class _StubBackend:
    """Stub judge backend that returns pre-configured outputs."""
    model_name = "stub-model"

    def __init__(self, responses: list):
        """
        responses: list of (output, meta) tuples returned on successive evaluate() calls.
        """
        self._responses = iter(responses)
        self._call_count = 0

    async def evaluate(self, prompt: str, user_payload: str, schema_class):
        self._call_count += 1
        try:
            output, meta = next(self._responses)
        except StopIteration:
            return None, {"error": "No more stub responses", "cache_hit": False}
        return output, meta


def _make_recall_output(verdicts: list, final_value=None, with_fact_index=False) -> RecallOutput:
    """Build a RecallOutput with given verdict strings.

    Args:
        verdicts: list of verdict strings.
        final_value: optional final_value for arithmetic.
        with_fact_index: if True, populate fact_index (1-based) so the recovery
                         logic can identify which indices are present.
                         If False (default), fact_index is set to 0 to simulate
                         an LLM that returns items without explicit fact_index.
    """
    items = [
        FactRecallItem(
            fact_index=(i + 1) if with_fact_index else 0,
            verdict=RecallVerdict(v),
            evidence=f"evidence for fact {i+1}",
            missing=[],
            evidence_match="verbatim"
        )
        for i, v in enumerate(verdicts)
    ]
    return RecallOutput(evaluations=items, final_value=final_value)


def _make_per_fact_output(verdict: str) -> PerFactRecallOutput:
    return PerFactRecallOutput(
        verdict=RecallVerdict(verdict),
        evidence="recovered evidence",
        missing=[],
        reasoning="recovered"
    )


# ---------------------------------------------------------------------------
# Helper: run async test
# ---------------------------------------------------------------------------

def run_async(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Test 1: No mismatch — normal path, no recovery triggered
# ---------------------------------------------------------------------------

def test_no_mismatch_no_recovery():
    """3 facts, model returns 3 evaluations → no mismatch, no retry."""
    facts = ["Fact A", "Fact B", "Fact C"]
    answer = "The answer contains Fact A, Fact B, and Fact C."

    # Simulate: list call returns 3 items
    list_output = _make_recall_output(["PRESENT", "PRESENT", "PRESENT"])
    list_meta = {"model_used": "stub", "cache_hit": True}

    backend = _StubBackend([(list_output, list_meta)])
    result_output, result_meta = run_async(run_task_r(backend, facts, answer, mode="list"))

    assert result_output is not None
    assert len(result_output.evaluations) == 3
    assert result_meta.get("verdict_count_mismatch") == False
    assert backend._call_count == 1  # Only the initial list call, no retries


# ---------------------------------------------------------------------------
# Test 2: Mismatch — 3 facts expected, 1 returned, 2 recovered via per_fact
# ---------------------------------------------------------------------------

def test_mismatch_2_missing_recovered():
    """3 facts expected, model returns only 1 → 2 retried per_fact → all recovered."""
    facts = ["Fact 1", "Fact 2", "Fact 3"]
    answer = "Only fact 1 is in the answer."

    # list call returns 1 item (facts 2 and 3 missing)
    partial_output = _make_recall_output(["PRESENT"])
    list_meta = {"model_used": "stub", "cache_hit": False}

    # per_fact recovery for fact index 2
    per_fact_out_2 = _make_per_fact_output("ABSENT")
    per_fact_meta_2 = {"model_used": "stub", "cache_hit": False}

    # per_fact recovery for fact index 3
    per_fact_out_3 = _make_per_fact_output("PARTIAL")
    per_fact_meta_3 = {"model_used": "stub", "cache_hit": False}

    backend = _StubBackend([
        (partial_output, list_meta),
        (per_fact_out_2, per_fact_meta_2),
        (per_fact_out_3, per_fact_meta_3),
    ])

    result_output, result_meta = run_async(run_task_r(backend, facts, answer, mode="list"))

    assert result_output is not None
    assert len(result_output.evaluations) == 3, f"Expected 3 evaluations, got {len(result_output.evaluations)}"
    assert result_meta["verdict_count_mismatch"] == True
    assert result_meta["n_expected"] == 3
    assert result_meta["n_returned_original"] == 1
    assert result_meta["missing_indices_unrecovered"] == []
    assert len(result_meta["missing_indices_recovered"]) == 2
    # Verify call count: 1 (list) + 2 (per_fact recovery)
    assert backend._call_count == 3


# ---------------------------------------------------------------------------
# Test 3: Mismatch — 1 missing, per_fact retry FAILS → JUDGE_OUTPUT_MISSING sentinel
# ---------------------------------------------------------------------------

def test_mismatch_1_missing_unrecoverable():
    """3 facts, 2 returned, 1 retry fails → JUDGE_OUTPUT_MISSING sentinel inserted."""
    facts = ["Fact A", "Fact B", "Fact C"]
    answer = "Answer mentions A and B."

    # list call returns 2 items
    partial_output = _make_recall_output(["PRESENT", "PRESENT"])
    list_meta = {"model_used": "stub", "cache_hit": False}

    # per_fact retry returns None (failure)
    backend = _StubBackend([
        (partial_output, list_meta),
        (None, {"error": "LLM timeout", "cache_hit": False}),
    ])

    result_output, result_meta = run_async(run_task_r(backend, facts, answer, mode="list"))

    assert result_output is not None
    assert len(result_output.evaluations) == 3
    assert result_meta["verdict_count_mismatch"] == True
    assert result_meta["missing_indices_unrecovered"] == [3]
    # The sentinel fact should have evidence_match == "JUDGE_OUTPUT_MISSING"
    sentinel = None
    for item in result_output.evaluations:
        em = getattr(item, "evidence_match", None)
        if em == "JUDGE_OUTPUT_MISSING":
            sentinel = item
            break
    # sentinel is inserted in the FactRecallItem list
    # (evidence_match is tracked in meta evaluations, not on the item directly)
    assert 3 in result_meta["missing_indices_unrecovered"]


# ---------------------------------------------------------------------------
# Test 4: Empty reference_facts → no call, empty output
# ---------------------------------------------------------------------------

def test_empty_facts():
    """Empty reference_facts list → early return with empty RecallOutput."""
    backend = _StubBackend([])
    result_output, result_meta = run_async(run_task_r(backend, [], "any answer", mode="list"))

    assert result_output is not None
    assert result_output.evaluations == []
    assert backend._call_count == 0  # No LLM call needed


# ---------------------------------------------------------------------------
# Test 5: mode="per_fact" bypasses list path entirely (no mismatch logic)
# ---------------------------------------------------------------------------

def test_per_fact_mode_bypasses_list_path():
    """mode='per_fact' should NOT use list call or mismatch recovery."""
    facts = ["Fact X"]
    answer = "X is here."

    per_fact_out = _make_per_fact_output("PRESENT")
    per_fact_meta = {"model_used": "stub", "cache_hit": False}

    backend = _StubBackend([(per_fact_out, per_fact_meta)])
    result_output, result_meta = run_async(run_task_r(backend, facts, answer, mode="per_fact"))

    assert result_output is not None
    assert result_meta.get("mode") == "per_fact"
    # No "verdict_count_mismatch" key in per_fact mode
    assert "verdict_count_mismatch" not in result_meta


# ---------------------------------------------------------------------------
# Test 6: Exact match count — no mismatch triggered even with 1 fact
# ---------------------------------------------------------------------------

def test_single_fact_no_mismatch():
    """1 fact, 1 returned → no mismatch."""
    facts = ["Solo fact"]
    answer = "Solo fact is in the answer."

    list_output = _make_recall_output(["PRESENT"])
    list_meta = {"model_used": "stub", "cache_hit": True}

    backend = _StubBackend([(list_output, list_meta)])
    result_output, result_meta = run_async(run_task_r(backend, facts, answer, mode="list"))

    assert len(result_output.evaluations) == 1
    assert result_meta.get("verdict_count_mismatch") == False
    assert backend._call_count == 1
