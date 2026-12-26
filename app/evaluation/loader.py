"""Dataset loader for app/evaluation/cases.json."""

from __future__ import annotations

import json
from pathlib import Path

from app.evaluation.websites import get_website_registry
from app.schema.models import LiveEvalCase

DEFAULT_CASES_PATH = Path(__file__).resolve().parent / "cases.json"


def get_live_eval_cases(dataset_path: Path | str | None = None) -> list[LiveEvalCase]:
    path = Path(dataset_path) if dataset_path else DEFAULT_CASES_PATH
    raw = json.loads(path.read_text(encoding="utf-8"))
    cases = [LiveEvalCase.model_validate(item) for item in raw]

    registry = get_website_registry()
    for c in cases:
        base = registry[c.app_id].base_url.rstrip("/")
        if c.entry_url.startswith("__BASE_URL__"):
            c.entry_url = c.entry_url.replace("__BASE_URL__", base, 1)
    return cases


def get_live_case_by_id(
    case_id: str, dataset_path: Path | str | None = None
) -> LiveEvalCase | None:
    for c in get_live_eval_cases(dataset_path=dataset_path):
        if c.case_id == case_id:
            return c
    return None
