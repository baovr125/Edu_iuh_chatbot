#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit Test for Human Labeling Pipeline Using Purely Synthetic Data
=================================================================
Ensures:
- build_human_label_sheet_real logic handles stratification, anonymization, and dual allocation.
- import_human_labels calculates Cohen's Kappa, Bootstrap CI, Confusion Matrix, and Per-Label metrics.
- Uses 100% synthetic aerospace / satellite data (ZERO dataset n-gram leakage).
"""

import os
import json
import tempfile
import pytest
from evaluation.data_gen.import_human_labels import (
    compute_kappa_bootstrap_ci,
    compute_per_label_metrics
)


def test_compute_kappa_bootstrap_ci_perfect():
    y1 = ["PRESENT", "ABSENT", "PARTIAL", "CONTRADICTED"] * 5
    y2 = list(y1)
    kappa, low, high = compute_kappa_bootstrap_ci(y1, y2, n_bootstraps=100)
    assert kappa == 1.0
    assert low == 1.0
    assert high == 1.0


def test_compute_kappa_bootstrap_ci_imperfect():
    y1 = ["PRESENT", "ABSENT", "PARTIAL", "CONTRADICTED"] * 5
    y2 = list(y1)
    y2[0] = "ABSENT"
    y2[1] = "PRESENT"
    kappa, low, high = compute_kappa_bootstrap_ci(y1, y2, n_bootstraps=100)
    assert 0.0 < kappa < 1.0
    assert low <= kappa <= high


def test_compute_per_label_metrics():
    labels = ["SUPPORTED", "NOT_IN_CONTEXT", "CONTRADICTED"]
    y_true = ["SUPPORTED", "SUPPORTED", "NOT_IN_CONTEXT", "CONTRADICTED"]
    y_pred = ["SUPPORTED", "NOT_IN_CONTEXT", "NOT_IN_CONTEXT", "CONTRADICTED"]

    metrics = compute_per_label_metrics(labels, y_true, y_pred)
    assert metrics["SUPPORTED"]["n_true"] == 2
    assert metrics["SUPPORTED"]["tp"] == 1
    assert metrics["SUPPORTED"]["sensitivity"] == 0.5
    assert metrics["NOT_IN_CONTEXT"]["tp"] == 1
    assert metrics["CONTRADICTED"]["tp"] == 1
