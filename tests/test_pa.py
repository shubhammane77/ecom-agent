"""Tests for PersonalAssistant memory, @tool domain tools, and PydanticAI shopping agent."""

from __future__ import annotations

import asyncio

from pydantic_ai.models.test import TestModel

from app.agent.shopping_agent import create_shopping_agent
from app.evaluation.loader import get_live_case_by_id
from app.schema.agent_io import FinishTask, HumanHandoff
from app.schema.models import RunTrace
from app.tools.deps import AgentDeps
from app.tools.pa import PersonalAssistant, domain_tools


def test_pa_queries_are_recorded_in_trace() -> None:
    case = get_live_case_by_id("spree_01_pa_size_bag_and_shipping")
    assert case is not None
    trace = RunTrace()
    pa = PersonalAssistant(case.pa_context, trace)

    prefs = pa.get_preferences(["color"])
    assert prefs["color"] == "Clear"
    assert "preferences" in trace.pa_queries

    snap = pa.full_snapshot()
    assert "shipping_profile" in snap
    assert "full_snapshot" in trace.pa_queries


def test_domain_tools_registered_with_pydantic_ai_decorator() -> None:
    assert "query_pa" in domain_tools.tools
    assert "check_missing_specs" in domain_tools.tools


def test_pydantic_ai_agent_calls_domain_tools_and_returns_structured_output() -> None:
    case = get_live_case_by_id("spree_02_missing_user_spec_handoff")
    assert case is not None
    trace = RunTrace()
    pa = PersonalAssistant(case.pa_context, trace)
    deps = AgentDeps(case=case, pa=pa, trace=trace)

    agent = create_shopping_agent(model=TestModel(), mcp_toolset=None)
    result = asyncio.run(agent.run("Check PA memory and return a structured result.", deps=deps))

    assert isinstance(result.output, (FinishTask, HumanHandoff))
    assert len(trace.pa_queries) >= 1
