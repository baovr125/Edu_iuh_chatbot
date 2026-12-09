"""
LLM-as-a-Judge Evaluation Framework for IUH Academic Chatbot
"""
from evaluation.judge.schemas import (
    BehaviorType, DecompositionOutput, FactCheckVerdict, FactCheckOutput,
    RecallVerdict, RecallOutput, SufficiencyVerdict, SufficiencyOutput
)
from evaluation.judge.prompts import (
    JUDGE_PROMPT_VERSION, PROMPT_TASK_D, PROMPT_TASK_F, PROMPT_TASK_R, PROMPT_TASK_S
)
from evaluation.judge.judge_client import (
    BaseJudgeBackend, OllamaJudgeBackend, GeminiJudgeBackend
)
from evaluation.judge.sanitize import (
    strip_all_internal_tags, parse_self_reflection_tags, sanitize_generation_output, wrap_for_judge_sandbox
)
from evaluation.judge.tasks import (
    run_task_d, run_task_f, run_task_r, run_task_s
)
from evaluation.judge.aggregate import (
    compute_bootstrap_ci, compute_mcnemar_p_value, holm_bonferroni_correction,
    evaluate_sample_metrics, aggregate_dataset_metrics
)
