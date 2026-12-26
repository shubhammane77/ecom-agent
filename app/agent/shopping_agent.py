"""Autonomous PydanticAI shopping agent powered by @tool domain tools + Playwright MCPToolset."""

from __future__ import annotations

from typing import Any, Callable

from pydantic_ai import Agent, UsageLimits
from pydantic_ai.capabilities import ProcessHistory
from pydantic_ai.models import Model
from pydantic_ai.toolsets import AbstractToolset

from app.agent.history import prune_old_screenshots, prune_old_snapshots
from app.agent.models import Provider, build_pydantic_ai_model, model_settings_for
from app.agent.prompts import SYSTEM_PROMPT, build_user_prompt
from app.schema.agent_io import AgentOutput, FinishTask, HumanHandoff
from app.schema.models import LiveEvalCase, RunTrace
from app.tools.deps import AgentDeps
from app.tools.pa import PersonalAssistant, domain_tools
from app.tools.playwright_mcp import build_playwright_mcp_toolset


def create_shopping_agent(
    model: Model | str,
    mcp_toolset: AbstractToolset[AgentDeps] | None = None,
) -> Agent[AgentDeps, AgentOutput]:
    """Construct the PydanticAI shopping agent with domain @tools + optional Playwright MCP toolset."""
    toolsets: list[AbstractToolset[AgentDeps]] = [domain_tools]
    if mcp_toolset is not None:
        toolsets.append(mcp_toolset)

    return Agent(
        model=model,
        deps_type=AgentDeps,
        output_type=AgentOutput,
        instructions=SYSTEM_PROMPT,
        toolsets=toolsets,
        capabilities=[
            ProcessHistory(prune_old_snapshots),
            ProcessHistory(prune_old_screenshots),
        ],
    )


async def run_shopping_agent(
    case: LiveEvalCase,
    pa: PersonalAssistant,
    trace: RunTrace,
    provider: Provider = "openai",
    api_key: str | None = None,
    model: str | None = None,
    headless: bool = False,
    max_steps: int = 40,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> AgentOutput:
    """Run the PydanticAI shopping agent end-to-end against Playwright MCP and populate `trace`."""
    llm_model, chosen_model = build_pydantic_ai_model(provider=provider, model=model, api_key=api_key)
    deps = AgentDeps(case=case, pa=pa, trace=trace, on_progress=on_progress, max_steps=max_steps)

    trace.log("model_selected", model=chosen_model, provider=provider)
    deps.emit("model_selected", model=chosen_model, detail=f"Using {chosen_model} (PydanticAI + @playwright/mcp)")

    mcp_toolset = build_playwright_mcp_toolset(
        headless=headless,
        strip_iframe_refs=case.strip_iframe_refs,
    )
    agent = create_shopping_agent(model=llm_model, mcp_toolset=mcp_toolset)

    settings = model_settings_for(chosen_model)
    result = await agent.run(
        build_user_prompt(case),
        deps=deps,
        model_settings=settings,
        usage_limits=UsageLimits(request_limit=max_steps),
    )

    usage = result.usage()
    trace.token_usage = {
        "model": chosen_model,
        "prompt_tokens": int(usage.input_tokens or 0),
        "completion_tokens": int(usage.output_tokens or 0),
        "total_tokens": int(usage.total_tokens or 0),
    }
    trace.log("token_usage", **trace.token_usage)

    output = result.output
    if isinstance(output, HumanHandoff):
        trace.handoff = output.model_dump()
        if output.final_url and not trace.final_url:
            trace.final_url = output.final_url
        trace.log("trigger_human_handoff", payload=trace.handoff)
        trace.notes = (
            f"Handed off ({output.reason}, model={chosen_model}, "
            f"tokens={trace.token_usage['total_tokens']}): {output.message}"
        )
        deps.emit(
            "handoff",
            tool="HumanHandoff",
            detail=f"Handoff {output.reason}: {output.message}",
            url=trace.final_url,
            token_usage=trace.token_usage,
        )
    elif isinstance(output, FinishTask):
        trace.finish_summary = output.summary
        if output.order_confirmed:
            trace.order_confirmed = True
        if output.final_url and not trace.final_url:
            trace.final_url = output.final_url
        trace.log("finish_task", summary=output.summary, order_confirmed=output.order_confirmed)
        trace.notes = (
            f"Finished (model={chosen_model}, tokens={trace.token_usage['total_tokens']}): {output.summary}"
        )
        deps.emit(
            "finish",
            tool="FinishTask",
            detail=output.summary,
            url=trace.final_url,
            token_usage=trace.token_usage,
        )

    return output
