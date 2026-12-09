#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Numeric Check Module — Phase D
===============================
Deterministic numeric equivalence checking for LLM judge post-processing.

Provides:
  - extract_numbers(text)        → List[str]
  - are_equivalent(a, b)         → bool
  - fact_numeric_override(fact, candidate) → Tuple[bool, List[str]]

Design rules (from task spec):
  - Handles: ratio-to-percent (0.2 ↔ 20%), leading zeros (2.0 ↔ 2.00),
             comma/dot decimal (1,5 ↔ 1.5)
  - Does NOT apply letter-to-number conversions
  - Does NOT apply to subset == "ARITHMETIC_REASONING" (caller's responsibility
    to pass subset; function still works but callers should use final_value instead)
  - Does NOT replace any existing judge verdict — only provides an override signal

Run tests:
    /home/anhhao/miniconda3/envs/py311/bin/pytest evaluation/judge/test_numeric_check.py -v
"""

import re
from typing import List, Tuple


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_numbers(text: str) -> List[str]:
    """
    Extract all numeric tokens from text, returning them in canonical form.

    Rules:
    - Matches integers and decimals with . or , separator
    - Matches percentages (e.g., "20%") — stored WITHOUT the percent sign,
      equivalent to the ratio-to-percent conversion target
    - Does NOT match letter-prefixed tokens like "2D", "K1", "mã5678"
    - Canonicalizes comma decimal → dot decimal (e.g. "1,5" → "1.5")
    - Strips trailing zeros after decimal point for comparison (2.00 → 2.0)
    - Does NOT match sequences that are part of words (uses word boundaries)

    Returns:
        List of canonical numeric strings (may contain duplicates if number
        appears multiple times in text).

    Examples:
        extract_numbers("20% of 0.2")        → ["20.0", "0.2"]
        extract_numbers("2.00 tín chỉ")      → ["2.0"]
        extract_numbers("1,5 điểm")          → ["1.5"]
        extract_numbers("mã SV 123456")      → ["123456.0"]   # 6-digit number
        extract_numbers("3A, B2, không có")  → []             # letter-digit tokens skipped
    """
    if not text:
        return []

    results: List[str] = []

    # Pattern: optional negative sign, digits with optional comma/dot separator,
    # optional trailing percent; must be preceded/followed by non-word-alphanumeric
    # (to skip "2D", "K1" etc. — these have a letter adjacent)
    pattern = re.compile(
        r"(?<![A-Za-zÀ-ỹ_\d])"       # not preceded by letter, underscore, or digit (avoids matching sub-digits of alphanumeric codes like D07)
        r"(-?)"                       # optional minus
        r"(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"  # number
        r"(%?)"                       # optional percent
        r"(?![A-Za-zÀ-ỹ_\d])"        # not followed by letter, underscore, or digit
    )

    for m in pattern.finditer(text):
        sign = m.group(1)
        raw_num = m.group(2)
        is_percent = bool(m.group(3))

        # Canonicalize: replace comma decimal separator with dot
        # Distinguish thousands separator from decimal:
        # "1,500" (thousands) vs "1,5" (decimal)
        # Heuristic: if the last separator group has exactly 3 digits → thousands; else → decimal
        raw_normalized = _canonicalize_number_string(raw_num)
        if raw_normalized is None:
            continue

        try:
            value = float(sign + raw_normalized)
        except ValueError:
            continue

        # For percent tokens, store the percentage value (not ratio)
        # e.g. "20%" → 20.0 (already as-is); "0.2" is kept as 0.2
        canonical = _float_to_canonical(value)
        results.append(canonical)

    return results


def are_equivalent(a: str, b: str) -> bool:
    """
    Check if two numeric strings represent the same mathematical value,
    considering:
      1. Ratio-to-percent equivalence: "0.2" ↔ "20%" → both convert to their
         float; check if one is 100× the other.
         In extract_numbers, percentages are stored AS-IS (20.0 not 0.2),
         so this function compares the stored canonical forms.
         IMPORTANT: This function operates on ALREADY-canonicalized values
         (output of extract_numbers). For raw string comparison with %, use
         _raw_are_equivalent below.
      2. Leading/trailing zero equivalence: "2.00" ↔ "2.0" ↔ "2"
      3. Comma/dot decimal: handled by extract_numbers before calling this

    Args:
        a: canonical numeric string (output of extract_numbers)
        b: canonical numeric string (output of extract_numbers)

    Returns:
        True if they represent the same value or ratio-to-percent equivalent.

    Examples:
        are_equivalent("20.0", "20.0")  → True
        are_equivalent("2.0", "2.00")   → True  (after canonicalization)
        are_equivalent("20.0", "0.2")   → True  (20% ↔ 0.2 ratio)
        are_equivalent("3.5", "3.6")    → False
    """
    try:
        fa = float(a)
        fb = float(b)
    except (ValueError, TypeError):
        return a.strip() == b.strip()

    # Direct equality (handles 2.0 ↔ 2.00 ↔ 2)
    if abs(fa - fb) < 1e-9:
        return True

    # Ratio-to-percent: one is 100× the other
    if abs(fa) > 1e-9 and abs(fa - fb * 100) < 1e-6:
        return True
    if abs(fb) > 1e-9 and abs(fb - fa * 100) < 1e-6:
        return True

    return False


def fact_numeric_override(
    fact: str,
    candidate: str,
    subset: str = ""
) -> Tuple[bool, List[str]]:
    """
    Deterministic numeric override check for a single reference fact.

    If the fact contains ≥1 number AND no equivalent number is found in the
    candidate answer, returns (True, missing_numbers_list).

    If the fact has no numbers, or all fact numbers are present in the candidate,
    returns (False, []).

    IMPORTANT: This does NOT apply to subset == "ARITHMETIC_REASONING".
    For arithmetic subsets, use the final_value field instead.

    Args:
        fact:      Reference fact text (atomic claim).
        candidate: Candidate answer text to check.
        subset:    Dataset subset label (e.g. "ARITHMETIC_REASONING").

    Returns:
        Tuple[bool, List[str]]:
          - override_flag: True if numeric mismatch detected
          - missing_nums: list of fact numbers not found in candidate

    Examples:
        fact_numeric_override("Học phí là 15,000,000 VND", "15000000")
            → (False, [])   # number is equivalent
        fact_numeric_override("3 tín chỉ", "5 tín chỉ")
            → (True, ["3.0"])
        fact_numeric_override("Không có số", "bất kỳ câu trả lời")
            → (False, [])   # no numbers in fact → no override
        fact_numeric_override("tỷ lệ 20%", "0.2", subset="ARITHMETIC_REASONING")
            → (False, [])   # skipped for arithmetic subset
    """
    # Rule: skip for ARITHMETIC_REASONING subset
    if subset and "ARITHMETIC" in subset.upper():
        return False, []

    fact_nums = extract_numbers(fact)
    if not fact_nums:
        return False, []

    candidate_nums = extract_numbers(candidate)
    missing: List[str] = []

    for fn in fact_nums:
        found = any(are_equivalent(fn, cn) for cn in candidate_nums)
        if not found:
            missing.append(fn)

    if missing:
        return True, missing
    return False, []


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _canonicalize_number_string(raw: str) -> str | None:
    """
    Convert a raw matched number string to a dot-decimal canonical form.
    Returns None if conversion fails.

    Examples:
        "1,5"       → "1.5"
        "1.500"     → "1500.0" if ambiguous (treat comma/dot last group as decimal)
        "1,500,000" → "1500000"
        "15000000"  → "15000000"
    """
    if not raw:
        return None

    # Count occurrences of , and .
    comma_count = raw.count(",")
    dot_count = raw.count(".")

    if comma_count == 0 and dot_count == 0:
        # Pure integer
        return raw

    # Both separators present: the LAST one is decimal, others are thousands
    # e.g. "1.500.000" (European thousands with dot) → 1500000
    # e.g. "1,500,000" (US thousands with comma) → 1500000
    # e.g. "1.500,25" → 1500.25
    # e.g. "1,500.25" → 1500.25
    if comma_count > 0 and dot_count > 0:
        # Find the last separator
        last_comma = raw.rfind(",")
        last_dot = raw.rfind(".")
        if last_comma > last_dot:
            # Last separator is comma → decimal comma
            # Dots are thousands separators
            integer_part = raw[:last_comma].replace(".", "").replace(",", "")
            decimal_part = raw[last_comma + 1:]
            return f"{integer_part}.{decimal_part}"
        else:
            # Last separator is dot → decimal dot
            commas_part = raw[:last_dot].replace(",", "")
            decimal_part = raw[last_dot + 1:]
            return f"{commas_part}.{decimal_part}"

    if comma_count > 0 and dot_count == 0:
        # Only commas
        parts = raw.split(",")
        # If last part has exactly 3 digits AND more than 1 part → thousands separator
        if len(parts) > 1 and len(parts[-1]) == 3 and all(p.isdigit() for p in parts):
            # Thousands: "1,500" → 1500
            return "".join(parts)
        else:
            # Decimal comma: "1,5" → "1.5"
            return raw.replace(",", ".", 1)

    if dot_count > 0 and comma_count == 0:
        # Only dots
        parts = raw.split(".")
        if len(parts) > 1 and len(parts[-1]) == 3 and all(p.isdigit() for p in parts):
            # Thousands: "1.500" → 1500
            return "".join(parts)
        else:
            # Decimal dot: "1.5" → "1.5"
            return raw

    return raw


def _float_to_canonical(value: float) -> str:
    """Convert float to canonical string, removing unnecessary trailing zeros."""
    if value == int(value) and abs(value) < 1e15:
        return str(float(value))  # e.g. 2.0
    s = f"{value:.10f}".rstrip("0")
    if s.endswith("."):
        s += "0"
    return s
