"""Shared pytest fixtures for the PydanticAI + Playwright MCP evaluation framework."""

from __future__ import annotations

import pytest

from app.evaluation.loader import get_live_case_by_id
from app.schema.models import LiveEvalCase, RunTrace


@pytest.fixture
def make_trace():
    def _make(case_id: str) -> tuple[LiveEvalCase, RunTrace]:
        case = get_live_case_by_id(case_id)
        assert case is not None, f"Unknown case_id: {case_id}"
        return case, RunTrace()

    return _make
