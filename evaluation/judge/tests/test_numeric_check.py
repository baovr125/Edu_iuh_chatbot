#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for evaluation/judge/numeric_check.py
================================================
Tests:
- extract_numbers: comma/dot decimals, percentages, trailing zeros, word boundaries (no 2D, K1)
- are_equivalent: ratio-to-percent (0.2 ↔ 20%), leading/trailing zeros (2.0 ↔ 2.00), precision
- fact_numeric_override: fact with/without numbers, candidate matching, subset skipping
"""

import pytest
from evaluation.judge.numeric_check import (
    extract_numbers,
    are_equivalent,
    fact_numeric_override
)


def test_extract_numbers_basic():
    # Comma and dot decimals
    assert "1.5" in extract_numbers("Điểm trung bình là 1,5 hoặc 1.5")
    # Thousands separator
    nums = extract_numbers("Học phí 15.000.000 VNĐ hoặc 15,000,000 đ")
    assert any(are_equivalent(n, "15000000.0") for n in nums)
    # Trailing zeros canonicalization
    assert any(are_equivalent(n, "2.0") for n in extract_numbers("Yêu cầu 2.00 tín chỉ hoặc 2.0"))


def test_extract_numbers_alphanumeric_skipping():
    # "2D", "K1", "mã5678" should not extract raw isolated numbers inappropriately
    text = "Sinh viên K1 lớp 2D mã5678 tham gia"
    extracted = extract_numbers(text)
    # Neither '1', '2', '5678' should match if tightly bounded by letters
    assert "2.0" not in extracted
    assert "1.0" not in extracted


def test_are_equivalent():
    # Identical
    assert are_equivalent("20.0", "20.0")
    assert are_equivalent("2.0", "2.00")
    assert are_equivalent("0.0", "0")
    
    # Ratio to percent (0.2 ↔ 20.0)
    assert are_equivalent("0.2", "20.0")
    assert are_equivalent("20.0", "0.2")
    assert are_equivalent("0.05", "5.0")
    
    # Non-equivalent
    assert not are_equivalent("3.5", "3.6")
    assert not are_equivalent("2.0", "3.0")
    assert not are_equivalent("10.0", "20.0")


def test_fact_numeric_override_match():
    fact = "Gói nghiên cứu vũ trụ yêu cầu tối thiểu 65 cảm biến và chỉ số 2.0."
    candidate_good = "Cần có từ 65 cảm biến trở lên và chỉ số đạt 2.00."
    override, missing = fact_numeric_override(fact, candidate_good)
    assert override is False
    assert len(missing) == 0


def test_fact_numeric_override_missing_number():
    fact = "Chu kỳ quỹ đạo vệ tinh kéo dài 4 vòng với 150 điểm mốc."
    candidate_bad = "Chu kỳ quỹ đạo vệ tinh kéo dài 4 vòng với 130 điểm mốc."
    override, missing = fact_numeric_override(fact, candidate_bad)
    assert override is True
    assert any(are_equivalent(m, "150.0") for m in missing)


def test_fact_numeric_override_no_numbers():
    fact = "Phi hành đoàn liên hệ trạm điều khiển để nhận chỉ dẫn mới."
    candidate = "Bạn hãy gửi tín hiệu về đài quan sát vũ trụ."
    override, missing = fact_numeric_override(fact, candidate)
    assert override is False
    assert missing == []


def test_fact_numeric_override_arithmetic_skip():
    fact = "Tổng ngân sách vệ tinh là 12,000,000 USD"
    candidate = "Tổng ngân sách vệ tinh là 10,000,000 USD"
    # When subset is arithmetic, it must not trigger override
    override, missing = fact_numeric_override(fact, candidate, subset="ARITHMETIC_REASONING")
    assert override is False
    assert missing == []


def test_fact_numeric_override_mutated_answer_triggers_override():
    # Synthetic aerospace claim with numbers
    fact = "Vận tốc quỹ đạo đạt mức 7.8 km/s và độ nghiêng quỹ đạo là 45 độ."
    # Mutated answer where 7.8 is shifted to 8.5 and 45 is shifted to 58
    candidate_mutated = "Vận tốc quỹ đạo đo được là 8.5 km/s và độ nghiêng quỹ đạo là 58 độ."
    override, missing = fact_numeric_override(fact, candidate_mutated)
    # Must trigger override because original numbers (7.8 and 45) are gone
    assert override is True
    assert len(missing) == 2
    assert any(are_equivalent(m, "7.8") for m in missing)
    assert any(are_equivalent(m, "45.0") for m in missing)

