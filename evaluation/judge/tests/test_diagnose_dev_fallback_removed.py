#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit test verifying removal of silent fallback to ground_truth_answer in diagnose_dev.py.
"""

import pytest
import re


def test_diagnose_dev_has_no_silent_fallback():
    """Verify that diagnose_dev.py does NOT assign para_ans = ans_gt."""
    with open("evaluation/run/diagnose_dev.py", "r", encoding="utf-8") as f:
        content = f.read()

    # Must NOT have silent fallback assignment
    assert not re.search(r"para_ans\s*=\s*ans_gt", content), (
        "Found forbidden fallback 'para_ans = ans_gt' in evaluation/diagnose_dev.py"
    )

    # Must raise RuntimeError with PARAPHRASE_TEXT_LOST
    assert "PARAPHRASE_TEXT_LOST" in content, (
        "PARAPHRASE_TEXT_LOST error check missing in evaluation/diagnose_dev.py"
    )
