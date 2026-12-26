"""PydanticAI LLM-as-a-Judge returning a structured JudgeVerdict."""

from __future__ import annotations

import json
from typing import Any

from pydantic_ai import Agent

from app.agent.models import Provider, build_pydantic_ai_model, model_settings_for, resolve_api_key
from app.schema.judge import JudgeVerdict
from app.schema.models import LiveEvalCase, RunTrace

JUDGE_INSTRUCTIONS = (
    "You are a strict evaluator of e-commerce shopping agents running on real websites. "
    "Grade the run from 0.0 to 1.0 against the case rubric, tool trace, final snapshot, and handoff/finish output."
)


async def run_llm_judge(
    case: LiveEvalCase,
    trace: RunTrace,
    provider: Provider | None = "openai",
    api_key: str | None = None,
    model: str | None = None,
) -> dict[str, Any] | None:
    if provider is None or not resolve_api_key(provider, api_key):
        return None

    prompt = (
        f"Case: {case.title}\n"
        f"User prompt: {case.user_prompt}\n"
        f"Expected behavior: {case.expected_behavior} (expected handoff reason: {case.expected_handoff_reason})\n"
        f"Budget: {case.budget_limit}\n"
        f"Rubric: {json.dumps(case.rubric_notes)}\n"
        f"Visited URLs: {json.dumps(trace.visited_urls[-10:])}\n"
        f"Final URL: {trace.final_url}\n"
        f"Order confirmed: {trace.order_confirmed}\n"
        f"Finish summary: {trace.finish_summary}\n"
        f"Handoff: {json.dumps(trace.handoff)}\n"
        f"Agent actions: {json.dumps(trace.actions)[:6000]}\n"
        f"Final snapshot excerpt: {trace.final_snapshot[:2500]}"
    )

    try:
        llm_model, chosen_model = build_pydantic_ai_model(provider=provider, model=model, api_key=api_key)
        judge_agent: Agent[None, JudgeVerdict] = Agent(
            model=llm_model,
            output_type=JudgeVerdict,
            instructions=JUDGE_INSTRUCTIONS,
        )
        result = await judge_agent.run(prompt, model_settings=model_settings_for(chosen_model))
        return result.output.model_dump()
    except Exception as exc:
        return {"error": str(exc)[:300]}
