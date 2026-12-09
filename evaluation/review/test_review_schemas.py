#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for Review Schemas & Pydantic Validators (Task H3 Step 1)
Tests:
1. Strict non-substring mapping of verdicts:
   - "UNSUPPORTED_STATEMENT" -> "UNSUPPORTED_STATEMENT" (MUST NOT become "ALL_SUPPORTED")
   - "NOT_SUPPORTED" -> "UNSUPPORTED_STATEMENT"
   - "PARTIALLY_SUPPORTED" -> "UNSUPPORTED_STATEMENT"
   - "CONTRADICTED" -> "HAS_CONTRADICTION"
2. Summary item {"overall_verdict": ...} positioned at the end of sentences list.
3. Overall verdict inferred strictly from sentence verdicts:
   - All sentences SUPPORTED -> ALL_SUPPORTED
   - At least 1 CONTRADICTED -> HAS_CONTRADICTION
   - At least 1 NOT_ENOUGH_INFO (and 0 CONTRADICTED) -> UNSUPPORTED_STATEMENT
4. Regression guard: Fail if any substring match maps "UNSUPPORTED" to "SUPPORTED".
"""

import pytest
from evaluation.review.review_schemas import (
    SentenceReviewItem, R1ReviewOutput
)


def test_sentence_verdict_normalization():
    item_supp = SentenceReviewItem(sentence="Câu 1", verdict="SUPPORTED", exact_quote="Trích dẫn 1")
    assert item_supp.verdict == "SUPPORTED"

    item_contra = SentenceReviewItem(sentence="Câu 2", verdict="CONTRADICTED", exact_quote="")
    assert item_contra.verdict == "CONTRADICTED"

    item_unsupp = SentenceReviewItem(sentence="Câu 3", verdict="UNSUPPORTED_STATEMENT", exact_quote="")
    assert item_unsupp.verdict == "NOT_ENOUGH_INFO"

    item_not_supp = SentenceReviewItem(sentence="Câu 4", verdict="NOT_SUPPORTED", exact_quote="")
    assert item_not_supp.verdict == "NOT_ENOUGH_INFO"

    item_part_supp = SentenceReviewItem(sentence="Câu 5", verdict="PARTIALLY_SUPPORTED", exact_quote="")
    assert item_part_supp.verdict == "NOT_ENOUGH_INFO"


def test_no_substring_false_support_bug():
    """Regression test for the critical bug where 'SUPPORT' in 'UNSUPPORTED_STATEMENT' mapped to ALL_SUPPORTED."""
    data = {
        "sentences": [],
        "overall_verdict": "UNSUPPORTED_STATEMENT",
        "summary": "Mệnh đề không có căn cứ"
    }
    output = R1ReviewOutput.model_validate(data)
    assert output.overall_verdict != "ALL_SUPPORTED", "CRITICAL REGRESSION: UNSUPPORTED mapped to ALL_SUPPORTED!"
    assert output.overall_verdict == "UNSUPPORTED_STATEMENT"


def test_summary_item_at_end_of_list_is_filtered():
    """Tests that a trailing summary dict in sentences list is parsed as overall verdict, not as an unsupported sentence."""
    raw = {
        "sentences": [
            {"sentence": "Mẫu văn bản kiểm thử số 1.", "verdict": "SUPPORTED", "exact_quote": "Mẫu văn bản kiểm thử số 1."},
            {"sentence": "Mẫu văn bản kiểm thử số 2.", "verdict": "SUPPORTED", "exact_quote": "Mẫu văn bản kiểm thử số 2."},
            {"overall_verdict": "ALL_SUPPORTED", "exact_quote": ""}
        ],
        "overall_verdict": "UNSUPPORTED_STATEMENT", # should be updated or reconciled
        "summary": "Derived from sentence list"
    }
    output = R1ReviewOutput.model_validate(raw)
    assert len(output.sentences) == 2, f"Expected 2 sentences, got {len(output.sentences)}"
    assert output.sentences[0].verdict == "SUPPORTED"
    assert output.sentences[1].verdict == "SUPPORTED"
    assert output.overall_verdict == "ALL_SUPPORTED"


def test_overall_verdict_reconciliation_from_sentences():
    # Case 1: All sentences supported
    s1 = [
        {"sentence": "Câu 1", "verdict": "SUPPORTED", "exact_quote": "q1"},
        {"sentence": "Câu 2", "verdict": "SUPPORTED", "exact_quote": "q2"}
    ]
    o1 = R1ReviewOutput.model_validate({"sentences": s1, "overall_verdict": "UNKNOWN"})
    assert o1.overall_verdict == "ALL_SUPPORTED"

    # Case 2: One contradicted sentence
    s2 = [
        {"sentence": "Câu 1", "verdict": "SUPPORTED", "exact_quote": "q1"},
        {"sentence": "Câu 2", "verdict": "CONTRADICTED", "exact_quote": ""}
    ]
    o2 = R1ReviewOutput.model_validate({"sentences": s2, "overall_verdict": "ALL_SUPPORTED"})
    assert o2.overall_verdict == "HAS_CONTRADICTION", "Must override ALL_SUPPORTED if any sentence is CONTRADICTED"

    # Case 3: One unsupported sentence
    s3 = [
        {"sentence": "Câu 1", "verdict": "SUPPORTED", "exact_quote": "q1"},
        {"sentence": "Câu 2", "verdict": "NOT_ENOUGH_INFO", "exact_quote": ""}
    ]
    o3 = R1ReviewOutput.model_validate({"sentences": s3, "overall_verdict": "ALL_SUPPORTED"})
    assert o3.overall_verdict == "UNSUPPORTED_STATEMENT", "Must override ALL_SUPPORTED if any sentence is NOT_ENOUGH_INFO"


def test_alternative_sentence_keys():
    raw = {
        "evaluation_results": [
            {"sentence_index": 1, "statement": "Quy chế áp dụng toàn trường.", "status": "SUPPORTED", "exact_quote": "Quy chế áp dụng toàn trường."}
        ],
        "overall_verdict": "SUPPORTED"
    }
    out = R1ReviewOutput.model_validate(raw)
    assert len(out.sentences) == 1
    assert out.sentences[0].sentence == "Quy chế áp dụng toàn trường."
    assert out.sentences[0].verdict == "SUPPORTED"
    assert out.overall_verdict == "ALL_SUPPORTED"
