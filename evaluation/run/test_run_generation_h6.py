#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Mutation Tests for Hardened Phase G Harness (Task H6 P2)
===============================================================
Tests via MockBackend (zero network calls):
1. test_assert_single_gemini_model
2. test_503_intermittent_then_success_generator_and_rewriter
3. test_503_exhausts_5_retries_and_aborts
4. test_429_minute_quota_waits_and_retries_same_key
5. test_429_daily_quota_rotates_key_same_model
6. test_rewriter_error_marks_valid_for_full_iuh_main_false
7. test_all_keys_exhausted_checkpoint_and_resume_no_overwrite
Plus mutation test suite runner verifying all 3 mutations are caught:
- Mutation 1: Disable 503 retry (`mutation_disable_retry_503 = True`)
- Mutation 2: Wrong key rotation (`mutation_wrong_key_rotation = True`)
- Mutation 3: Overwrite valid records (`mutation_overwrite_valid_records = True`)
"""

import os
import sys
import json
import asyncio
import hashlib
import tempfile
from pathlib import Path
from typing import List, Dict, Any, Callable
try:
    import pytest
except ImportError:
    pytest = None

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from evaluation.run.run_generation import (
    CallTracker,
    RewriterDiskCache,
    assert_single_gemini_model,
    call_gemini_strict,
    generate_full_iuh,
    run_generation_pipeline,
    BACKOFF_503_SECONDS,
)


class MockResponse:
    def __init__(self, text: str, prompt_tokens: int = 25, completion_tokens: int = 15, model_version: str = "gemini-3.5-flash-lite-001"):
        self.text = text
        self.model_version = model_version
        self.usage_metadata = type(
            "Usage", (), {"prompt_token_count": prompt_tokens, "candidates_token_count": completion_tokens}
        )()


class MockBackend:
    """Deterministic programmable mock backend for Phase G unit & mutation tests."""

    def __init__(self, handler: Callable[..., Any]):
        self.handler = handler
        self.calls: List[Dict[str, Any]] = []

    async def __call__(self, **kwargs) -> MockResponse:
        self.calls.append(dict(kwargs))
        res = self.handler(len(self.calls) - 1, **kwargs)
        if isinstance(res, Exception):
            raise res
        return res


def test_assert_single_gemini_model():
    # Exact match passes
    assert_single_gemini_model(["gemini-3.5-flash-lite"])

    # Multiple models or wrong model must fail
    for bad_list in (
        ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        ["gemini-3.1-flash-lite"],
        [],
    ):
        caught = False
        try:
            assert_single_gemini_model(bad_list)
        except RuntimeError as e:
            assert "strictly" in str(e)
            caught = True
        assert caught, f"Expected RuntimeError for {bad_list}"


def test_503_intermittent_then_success_generator_and_rewriter(
    mutate_disable_retry: bool = False,
):
    with tempfile.TemporaryDirectory() as tmpdir:
        sleeps: List[float] = []

        async def mock_sleep(sec: float):
            sleeps.append(sec)

        # Rewriter fails twice with 503 then returns valid JSON on attempt 3 (retries=2).
        # Generator fails 3 times (503, TimeoutError, 503) then succeeds on attempt 4 (retries=3).
        rew_attempts = 0
        gen_attempts = 0

        def handler(call_idx: int, **kwargs):
            nonlocal rew_attempts, gen_attempts
            cfg = kwargs["config"]
            if cfg == "full_iuh_rewriter":
                rew_attempts += 1
                if rew_attempts <= 2:
                    raise RuntimeError("503 UNAVAILABLE: Service temporarily overloaded")
                return MockResponse(
                    '{"route": "RETRIEVE_AND_GENERATE", "need_retrieval": true, "intent": "REGULATION", "queries": ["quy chế học vụ"]}'
                )
            else:
                gen_attempts += 1
                if gen_attempts == 1:
                    raise RuntimeError("503 Service Unavailable")
                if gen_attempts == 2:
                    raise TimeoutError("Request timed out after 30.0s")
                if gen_attempts == 3:
                    raise RuntimeError("503 UNAVAILABLE")
                return MockResponse(
                    "Sinh viên cần đạt tối thiểu 2.00.\n<self_reflection>{\"doc_relevance\": \"YES\", \"conflict_detected\": \"NO\", \"answer_confidence\": \"HIGH\"}</self_reflection>"
                )

        backend = MockBackend(handler)
        tracker = CallTracker(
            daily_budget=100,
            dataset_stem="test_503",
            runs_dir=tmpdir,
            keys_override=["k0", "k1", "k2"],
            backend_fn=backend,
            sleep_fn=mock_sleep,
        )
        tracker.mutation_disable_retry_503 = mutate_disable_retry

        rw_cache = RewriterDiskCache(os.path.join(tmpdir, "rw_cache.jsonl"))
        async def fake_ret(queries):
            return [{"id": "P1", "parent_id": "P1", "content": "ĐTBCTL tối thiểu 2.00."}], 0.95

        rec = asyncio.run(
            generate_full_iuh(
                "Điều kiện ĐTBCTL là gì?",
                rw_cache,
                sample_id="S_503",
                tracker=tracker,
                retrieval_multi_fn=fake_ret,
            )
        )

        assert rec["error"] is None, f"Expected success after 503 retries, got error={rec['error']}"
        assert rec["rewriter_retries"] == 2
        assert rec["generator_retries"] == 3
        assert rec["retries"] == 5
        assert rec["valid_for_full_iuh_main"] is True
        assert rec["rewriter_fallback_to_raw"] is False
        assert rec["model_returned"] == "gemini-3.5-flash-lite-001"
        assert sleeps == [5, 10, 5, 10, 20]

        log_path = os.path.join(tmpdir, "test_503", "_calls.log")
        with open(log_path, "r", encoding="utf-8") as f:
            logs = [json.loads(line) for line in f if line.strip()]
        assert len(logs) == 7
        assert logs[2]["status"] == "SUCCESS" and logs[2]["retries"] == 2
        assert logs[6]["status"] == "SUCCESS" and logs[6]["retries"] == 3


def test_503_exhausts_5_retries_and_aborts():
    with tempfile.TemporaryDirectory() as tmpdir:
        sleeps: List[float] = []

        async def mock_sleep(sec: float):
            sleeps.append(sec)

        def handler(call_idx: int, **kwargs):
            raise RuntimeError("503 UNAVAILABLE: Model overloaded")

        backend = MockBackend(handler)
        tracker = CallTracker(
            daily_budget=100,
            dataset_stem="test_503_abort",
            runs_dir=tmpdir,
            keys_override=["k0", "k1"],
            backend_fn=backend,
            sleep_fn=mock_sleep,
        )

        text, meta = asyncio.run(
            call_gemini_strict("Test prompt", sample_id="S_EXH", config="raw_base", tracker=tracker)
        )
        assert text == ""
        assert meta["error"] == "503_SERVICE_UNAVAILABLE"
        assert meta["retries"] == 5
        assert sleeps == BACKOFF_503_SECONDS  # [5, 10, 20, 40, 60]
        assert len(backend.calls) == 6  # 1 initial + 5 retries


def test_429_minute_quota_waits_and_retries_same_key():
    with tempfile.TemporaryDirectory() as tmpdir:
        sleeps: List[float] = []

        async def mock_sleep(sec: float):
            sleeps.append(sec)

        def handler(call_idx: int, **kwargs):
            if call_idx < 2:
                raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded per minute (RPM). Please retry in 35s.")
            return MockResponse("Câu trả lời thành công sau khi chờ hạn mức phút.")

        backend = MockBackend(handler)
        tracker = CallTracker(
            daily_budget=100,
            dataset_stem="test_429_min",
            runs_dir=tmpdir,
            keys_override=["k0", "k1", "k2"],
            backend_fn=backend,
            sleep_fn=mock_sleep,
        )

        text, meta = asyncio.run(
            call_gemini_strict("Câu hỏi?", sample_id="S_429M", config="raw_base", tracker=tracker)
        )
        assert meta["error"] is None
        assert meta["key_index"] == 0  # Same key used!
        assert meta["retries"] == 2
        assert sleeps == [35.0, 35.0]
        assert "thành công" in text


def test_429_daily_quota_rotates_key_same_model(
    mutate_wrong_rotation: bool = False,
):
    with tempfile.TemporaryDirectory() as tmpdir:
        sleeps: List[float] = []

        async def mock_sleep(sec: float):
            sleeps.append(sec)

        def handler(call_idx: int, **kwargs):
            k_idx = kwargs["key_index"]
            if k_idx == 0:
                raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded for metric: generate_requests_per_model_per_day")
            if k_idx == 1:
                raise RuntimeError("429 Daily quota exceeded (requests per day RPD limit reached)")
            return MockResponse("Trả lời từ khóa số 2 (index 2).")

        backend = MockBackend(handler)
        tracker = CallTracker(
            daily_budget=100,
            dataset_stem="test_429_day",
            runs_dir=tmpdir,
            keys_override=["key_A", "key_B", "key_C"],
            backend_fn=backend,
            sleep_fn=mock_sleep,
        )
        tracker.mutation_wrong_key_rotation = mutate_wrong_rotation

        text, meta = asyncio.run(
            call_gemini_strict("Câu hỏi?", sample_id="S_429D", config="raw_base", tracker=tracker)
        )
        assert meta["error"] is None, f"Expected key rotation to key_index=2 to succeed, got error={meta['error']}"
        assert meta["key_index"] == 2
        assert meta["model_used"] == "gemini-3.5-flash-lite"
        assert [c["key_index"] for c in backend.calls] == [0, 1, 2]
        assert all(c["model"] == "gemini-3.5-flash-lite" for c in backend.calls)


def test_rewriter_error_marks_valid_for_full_iuh_main_false():
    with tempfile.TemporaryDirectory() as tmpdir:
        def handler(call_idx: int, **kwargs):
            if kwargs["config"] == "full_iuh_rewriter":
                # Return non-JSON output causing rewriter parse failure -> fallback to raw query
                return MockResponse("Xin lỗi tôi không trả về JSON hợp lệ")
            return MockResponse("Câu trả lời từ generator sau khi rewriter lỗi.")

        backend = MockBackend(handler)
        tracker = CallTracker(
            daily_budget=100,
            dataset_stem="test_rw_err",
            runs_dir=tmpdir,
            keys_override=["k0"],
            backend_fn=backend,
        )
        rw_cache = RewriterDiskCache(os.path.join(tmpdir, "rw_cache.jsonl"))
        async def fake_ret(queries):
            return [{"id": "P1", "parent_id": "P1", "content": "Nội dung gốc."}], 0.9

        rec = asyncio.run(
            generate_full_iuh(
                "Học phí tín chỉ là bao nhiêu?",
                rw_cache,
                sample_id="S_RW_ERR",
                tracker=tracker,
                retrieval_multi_fn=fake_ret,
            )
        )
        assert rec["rewriter_fallback_to_raw"] is True
        assert rec["valid_for_full_iuh_main"] is False
        assert rec["rewriter_error"] is not None


def test_all_keys_exhausted_checkpoint_and_resume_no_overwrite(
    mutate_overwrite_valid: bool = False,
):
    with tempfile.TemporaryDirectory() as tmpdir:
        ds_path = os.path.join(tmpdir, "mini_eval.jsonl")
        samples = [
            {"id": "S001", "subset": "POLICY_FACTOID", "question": "Câu hỏi 1?", "ground_truth_parent_ids": ["P1"]},
            {"id": "S002", "subset": "POLICY_FACTOID", "question": "Câu hỏi 2?", "ground_truth_parent_ids": ["P2"]},
        ]
        with open(ds_path, "w", encoding="utf-8") as f:
            for s in samples:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")

        os.environ["GEMINI_MODELS"] = "gemini-3.5-flash-lite"
        os.environ["REWRITER_PROVIDER"] = "gemini"

        # Pre-populate a valid record for S001 (raw_base) with a distinct marker to verify it is NEVER overwritten
        s001_dir = os.path.join(tmpdir, "mini_eval", "raw_base")
        os.makedirs(s001_dir, exist_ok=True)
        s001_file = os.path.join(s001_dir, "S001.json")
        q1_sha = hashlib.sha256("Câu hỏi 1?".encode("utf-8")).hexdigest()
        original_valid_record = {
            "sample_id": "S001",
            "subset": "POLICY_FACTOID",
            "config": "raw_base",
            "answer_user_visible": "ORIGINAL_VALID_ANSWER_DO_NOT_OVERWRITE",
            "answer_raw": "ORIGINAL_VALID_ANSWER_DO_NOT_OVERWRITE",
            "model_used": "gemini-3.5-flash-lite",
            "valid_for_full_iuh_main": True,
            "question_sha256": q1_sha,
            "error": None,
        }
        with open(s001_file, "w", encoding="utf-8") as f:
            json.dump(original_valid_record, f, ensure_ascii=False, indent=2)

        # Pass 1: S001 is skipped (already valid), S002 hits 429 daily quota on all 3 keys -> checkpoints & stops
        def pass1_handler(call_idx: int, **kwargs):
            if kwargs["sample_id"] == "S001":
                return MockResponse("OVERWRITTEN_ANSWER_IF_BUGGY")
            raise RuntimeError("429 RESOURCE_EXHAUSTED: Daily quota exceeded (per day limit)")

        backend1 = MockBackend(pass1_handler)
        tracker1 = CallTracker(
            daily_budget=100,
            dataset_stem="mini_eval",
            runs_dir=tmpdir,
            keys_override=["k0", "k1", "k2"],
            backend_fn=backend1,
        )
        tracker1.mutation_overwrite_valid_records = mutate_overwrite_valid

        res1 = asyncio.run(
            run_generation_pipeline(
                dataset_path=ds_path,
                configs=["raw_base"],
                n_samples=2,
                order="sample",
                require_rewriter_provider="any",
                tracker=tracker1,
                runs_dir_override=tmpdir,
                skip_ollama_unload=True,
            )
        )
        assert res1["stop_reason"] == "429_ALL_KEYS_EXHAUSTED"

        # Verify S001 valid record was NOT overwritten
        with open(s001_file, "r", encoding="utf-8") as f:
            s001_after_p1 = json.load(f)
        assert s001_after_p1["answer_user_visible"] == "ORIGINAL_VALID_ANSWER_DO_NOT_OVERWRITE", (
            "Valid record S001 was overwritten!"
        )

        # Verify S002 does NOT have a valid record yet, and _checkpoint.json exists
        cp_file = os.path.join(tmpdir, "mini_eval", "_checkpoint.json")
        assert os.path.exists(cp_file)
        with open(cp_file, "r", encoding="utf-8") as f:
            cp = json.load(f)
        assert cp["stopped_at_sample_id"] == "S002"
        assert cp["stop_reason"] == "429_ALL_KEYS_EXHAUSTED"

        s002_file = os.path.join(tmpdir, "mini_eval", "raw_base", "S002.json")
        assert not os.path.exists(s002_file), "Aborted sample S002 should not be written as a record on disk!"

        # Pass 2: Resume with fresh keys -> S001 still untouched (0 calls), S002 succeeds (1 call)
        def pass2_handler(call_idx: int, **kwargs):
            return MockResponse(f"Fresh answer for {kwargs['sample_id']}")

        backend2 = MockBackend(pass2_handler)
        tracker2 = CallTracker(
            daily_budget=100,
            dataset_stem="mini_eval",
            runs_dir=tmpdir,
            keys_override=["k0_new"],
            backend_fn=backend2,
        )
        tracker2.mutation_overwrite_valid_records = mutate_overwrite_valid

        res2 = asyncio.run(
            run_generation_pipeline(
                dataset_path=ds_path,
                configs=["raw_base"],
                n_samples=2,
                order="sample",
                require_rewriter_provider="any",
                tracker=tracker2,
                runs_dir_override=tmpdir,
                skip_ollama_unload=True,
            )
        )
        assert res2["stop_reason"] is None
        assert res2["n_samples_complete_all_configs"] == 2
        assert len(backend2.calls) == 1 and backend2.calls[0]["sample_id"] == "S002"

        with open(s001_file, "r", encoding="utf-8") as f:
            s001_after_p2 = json.load(f)
        assert s001_after_p2["answer_user_visible"] == "ORIGINAL_VALID_ANSWER_DO_NOT_OVERWRITE"


def run_mutation_suite() -> Dict[str, List[str]]:
    """
    Executes the 3 mandatory mutations and verifies that each mutation is caught by the unit tests.
    Returns mapping of mutation_name -> list of failing test names.
    """
    failures_by_mutation: Dict[str, List[str]] = {}

    # Mutation 1: Disable 503 retry
    m1_fails = []
    try:
        test_503_intermittent_then_success_generator_and_rewriter(mutate_disable_retry=True)
    except AssertionError as e:
        m1_fails.append(f"test_503_intermittent_then_success_generator_and_rewriter ({str(e).splitlines()[0]})")
    failures_by_mutation["M1_disable_retry_503"] = m1_fails

    # Mutation 2: Wrong key rotation on 429 daily
    m2_fails = []
    try:
        test_429_daily_quota_rotates_key_same_model(mutate_wrong_rotation=True)
    except AssertionError as e:
        m2_fails.append(f"test_429_daily_quota_rotates_key_same_model ({str(e).splitlines()[0]})")
    failures_by_mutation["M2_wrong_key_rotation"] = m2_fails

    # Mutation 3: Overwrite valid existing records
    m3_fails = []
    try:
        test_all_keys_exhausted_checkpoint_and_resume_no_overwrite(mutate_overwrite_valid=True)
    except AssertionError as e:
        m3_fails.append(f"test_all_keys_exhausted_checkpoint_and_resume_no_overwrite ({str(e).splitlines()[0]})")
    failures_by_mutation["M3_overwrite_valid_records"] = m3_fails

    return failures_by_mutation


def test_mutations_are_caught():
    res = run_mutation_suite()
    assert len(res["M1_disable_retry_503"]) >= 1
    assert len(res["M2_wrong_key_rotation"]) >= 1
    assert len(res["M3_overwrite_valid_records"]) >= 1


if __name__ == "__main__":
    print("=== RUNNING PHASE G H6 UNIT TESTS ===")
    test_assert_single_gemini_model()
    print("PASS: test_assert_single_gemini_model")
    test_503_intermittent_then_success_generator_and_rewriter()
    print("PASS: test_503_intermittent_then_success_generator_and_rewriter")
    test_503_exhausts_5_retries_and_aborts()
    print("PASS: test_503_exhausts_5_retries_and_aborts")
    test_429_minute_quota_waits_and_retries_same_key()
    print("PASS: test_429_minute_quota_waits_and_retries_same_key")
    test_429_daily_quota_rotates_key_same_model()
    print("PASS: test_429_daily_quota_rotates_key_same_model")
    test_rewriter_error_marks_valid_for_full_iuh_main_false()
    print("PASS: test_rewriter_error_marks_valid_for_full_iuh_main_false")
    test_all_keys_exhausted_checkpoint_and_resume_no_overwrite()
    print("PASS: test_all_keys_exhausted_checkpoint_and_resume_no_overwrite")

    print("\n=== RUNNING PHASE G H6 MUTATION TESTS ===")
    mut_res = run_mutation_suite()
    for m_name, failed_tests in mut_res.items():
        print(f"Mutation {m_name} caught by {len(failed_tests)} failing test(s): {failed_tests}")
    test_mutations_are_caught()
    print("PASS: test_mutations_are_caught (all 3 mutations caught!)")
