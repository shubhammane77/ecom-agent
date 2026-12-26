"""Tests for website registry and app/evaluation/cases.json loader."""

from __future__ import annotations

from app.evaluation.loader import get_live_eval_cases
from app.evaluation.websites import get_website_registry


def test_registry_has_seven_real_websites_and_no_mocks() -> None:
    registry = get_website_registry()
    assert len(registry) == 7
    for target in registry.values():
        assert target.base_url.startswith(("http://", "https://"))
        assert "mock" not in target.name.lower()


def test_eval_cases_load_and_resolve_urls() -> None:
    cases = get_live_eval_cases()
    assert len(cases) >= 10
    registry = get_website_registry()
    for c in cases:
        assert c.app_id in registry
        assert not c.entry_url.startswith("__BASE_URL__")
        assert c.entry_url.startswith(("http://", "https://"))
