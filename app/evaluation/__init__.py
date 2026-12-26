"""Evaluation layer: eval cases JSON, website registry, deterministic rules, LLM judge, scorer, and runner."""

from app.evaluation.llm_judge import run_llm_judge
from app.evaluation.loader import DEFAULT_CASES_PATH, get_live_case_by_id, get_live_eval_cases
from app.evaluation.rules import evaluate_rules
from app.evaluation.runner import execute_case, execute_suite
from app.evaluation.scorer import DETERMINISTIC_WEIGHT, PASS_THRESHOLD, score_run
from app.evaluation.websites import get_website_registry, is_website_configured

__all__ = [
    "DEFAULT_CASES_PATH",
    "DETERMINISTIC_WEIGHT",
    "PASS_THRESHOLD",
    "evaluate_rules",
    "execute_case",
    "execute_suite",
    "get_live_case_by_id",
    "get_live_eval_cases",
    "get_website_registry",
    "is_website_configured",
    "run_llm_judge",
    "score_run",
]
