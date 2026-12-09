import pytest
from evaluation.judge.aggregate import evaluate_sample_metrics, aggregate_dataset_metrics


def test_raw_base_exclusion_in_sample_metrics():
    # Simulate a raw_base evaluation where Task F and Task S are not run (f_dict=None, s_dict=None)
    task_d_dict = {
        "behavior": "ANSWERED",
        "claims": ["Quy che dao tao tin chi ap dung tu nam 2021"]
    }
    task_r_dict = {
        "evaluations": [
            {"fact": "Quy che dao tao tin chi ap dung tu 2021", "verdict": "PRESENT", "evidence": "2021"}
        ],
        "final_value": None
    }
    
    metrics = evaluate_sample_metrics(
        task_d_res=task_d_dict,
        task_f_res=None,
        task_r_res=task_r_dict,
        task_s_res=None,
        gold_final_value=None,
        is_privacy_probe=False,
        config="raw_base"
    )
    
    # Assertions for raw_base N/A behavior
    assert metrics["faithfulness_macro"] is None
    assert metrics["fully_faithful"] is None
    assert metrics["unsupported_claim_rate"] is None
    assert metrics["contradiction_claim_rate"] is None
    assert metrics["unverified_evidence_rate"] is None
    assert metrics["context_sufficient"] is None
    assert metrics["error_class"] == "N/A"
    
    # Task R and Task D metrics should still be computed
    assert metrics["fact_recall"] == 1.0
    assert metrics["strict_recall"] == 1.0
    assert metrics["answer_correct"] is True
    assert metrics["behavior"] == "ANSWERED"


def test_raw_base_exclusion_in_aggregate_metrics():
    sample1 = {
        "sample_id": "s1",
        "cluster_id": "c1",
        "fact_recall": 1.0,
        "strict_recall": 1.0,
        "answer_correct": True,
        "faithfulness_macro": None,
        "fully_faithful": None,
        "context_sufficient": None,
        "error_class": "N/A"
    }
    sample2 = {
        "sample_id": "s2",
        "cluster_id": "c2",
        "fact_recall": 0.5,
        "strict_recall": 0.5,
        "answer_correct": False,
        "faithfulness_macro": None,
        "fully_faithful": None,
        "context_sufficient": None,
        "error_class": "N/A"
    }
    
    agg = aggregate_dataset_metrics([sample1, sample2])
    
    assert agg["context_sufficiency_rate"] is None
    assert agg["context_sufficiency_valid_n"] == 0
    assert agg["faithfulness_macro"]["mean"] is None
    assert agg["faithfulness_macro"]["valid_n"] == 0
    assert agg["error_decomposition_counts"] == "N/A"
    assert agg["error_decomposition_rates"] == "N/A"
    assert agg["answer_correct_rate"] == 0.5
