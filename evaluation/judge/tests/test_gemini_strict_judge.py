#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests (no network) for GeminiStrictJudgeBackend (H7). Synthetic content only."""

import asyncio
import json
import os
import sys
import tempfile
from types import SimpleNamespace

import pytest

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from pydantic import BaseModel
from evaluation.judge.judge_client import (
    GeminiStrictJudgeBackend, JudgeQuotaExhausted, make_judge_backend, classify_judge_error,
)


class Out(BaseModel):
    ok: bool


def _resp(text='{"ok": true}'):
    return SimpleNamespace(text=text, usage_metadata=None, model_version="mock-returned")


def _make(tmp, script, keys=("k0", "k1"), model="gemini-3.1-flash-lite", **kw):
    sleeps = []
    calls = []

    async def backend_fn(api_key, key_index, model, system_prompt, user_content):
        calls.append((key_index, model, system_prompt, user_content))
        step = script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    async def sleep_fn(s):
        sleeps.append(s)

    b = GeminiStrictJudgeBackend(
        model_name=model, cache_file=os.path.join(tmp, "c.jsonl"), delay_sec=0,
        keys=list(keys), calls_log=os.path.join(tmp, "calls.log"),
        backend_fn=backend_fn, sleep_fn=sleep_fn, **kw,
    )
    return b, sleeps, calls


def run(coro):
    return asyncio.run(coro)


def test_503_then_success_uses_backoff_schedule():
    with tempfile.TemporaryDirectory() as tmp:
        b, sleeps, _ = _make(tmp, [RuntimeError("503 UNAVAILABLE"), RuntimeError("503 UNAVAILABLE"), _resp()])
        out, meta = run(b.evaluate("sys", "usr", Out))
        assert out.ok is True
        assert sleeps == [5, 10]
        log = [json.loads(l) for l in open(os.path.join(tmp, "calls.log"))]
        assert [r["status"] for r in log] == ["ERROR", "ERROR", "SUCCESS"]
        assert log[-1]["retries"] == 2 and log[-1]["model_returned"] == "mock-returned"


def test_503_exhausted_raises_after_five_retries():
    with tempfile.TemporaryDirectory() as tmp:
        b, sleeps, _ = _make(tmp, [RuntimeError("503 UNAVAILABLE")] * 6)
        with pytest.raises(JudgeQuotaExhausted):
            run(b.evaluate("sys", "usr", Out))
        assert sleeps == [5, 10, 20, 40, 60]


def test_429_minute_waits_same_key():
    with tempfile.TemporaryDirectory() as tmp:
        b, sleeps, calls = _make(tmp, [RuntimeError("429 RESOURCE_EXHAUSTED. Please retry in 35s"), _resp()])
        run(b.evaluate("sys", "usr", Out))
        assert sleeps == [35.0]
        assert [c[0] for c in calls] == [0, 0]


def test_429_daily_rotates_key_then_exhausts():
    with tempfile.TemporaryDirectory() as tmp:
        b, _, calls = _make(tmp, [RuntimeError("429 quota exceeded per day"), _resp()])
        run(b.evaluate("sys", "usr", Out))
        assert [c[0] for c in calls] == [0, 1]
    with tempfile.TemporaryDirectory() as tmp:
        b, _, _ = _make(tmp, [RuntimeError("429 quota exceeded per day")] * 2)
        with pytest.raises(JudgeQuotaExhausted):
            run(b.evaluate("sys", "usr", Out))


def test_cache_makes_rerun_free_and_resumable():
    with tempfile.TemporaryDirectory() as tmp:
        b, _, calls = _make(tmp, [_resp()])
        run(b.evaluate("sys", "usr", Out))
        run(b.evaluate("sys", "usr", Out))
        assert len(calls) == 1


def test_gemma_folds_system_prompt_is_not_applicable_to_mock_but_model_allowed():
    with tempfile.TemporaryDirectory() as tmp:
        b, _, calls = _make(tmp, [_resp()], model="gemma-4-31b-it")
        run(b.evaluate("SYSPROMPT", "usr", Out))
        assert calls[0][1] == "gemma-4-31b-it"


def test_judge_must_differ_from_generator():
    with tempfile.TemporaryDirectory() as tmp:
        with pytest.raises(ValueError):
            GeminiStrictJudgeBackend(model_name="gemini-3.5-flash-lite", keys=["k"], cache_file=os.path.join(tmp, "c"))
        GeminiStrictJudgeBackend(model_name="gemini-3.5-flash-lite", keys=["k"],
                                 cache_file=os.path.join(tmp, "c"), allow_generator_model=True)


def test_max_calls_budget_raises():
    with tempfile.TemporaryDirectory() as tmp:
        b, _, _ = _make(tmp, [_resp(), _resp()], max_calls=1)
        run(b.evaluate("sys", "u1", Out))
        with pytest.raises(JudgeQuotaExhausted):
            run(b.evaluate("sys", "u2", Out))


def test_classify():
    assert classify_judge_error(RuntimeError("429 retry in 120s"))[0] == "429_DAILY_QUOTA"
    assert classify_judge_error(RuntimeError("boom"))[0] == "OTHER_ERROR"
