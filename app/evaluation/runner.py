"""Evaluation runner: executes a LiveEvalCase via the PydanticAI agent and grades it."""

from __future__ import annotations

from typing import Any, Callable

from app.agent.models import Provider, resolve_api_key
from app.agent.shopping_agent import run_shopping_agent
from app.evaluation.llm_judge import run_llm_judge
from app.evaluation.rules import evaluate_rules
from app.evaluation.scorer import score_run
from app.evaluation.websites import get_website_registry, is_website_configured
from app.schema.models import AgentMode, LiveEvalCase, LiveEvalReport, RunTrace
from app.tools.pa import PersonalAssistant


def _unwrap_error(exc: BaseException) -> str:
    if isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        return "; ".join(_unwrap_error(sub) for sub in exc.exceptions)
    return f"{type(exc).__name__}: {exc}"


def _trace_summary(trace: RunTrace) -> dict[str, Any]:
    return {
        "visited_urls": trace.visited_urls[-10:],
        "final_url": trace.final_url,
        "order_confirmed": trace.order_confirmed,
        "pa_queries": trace.pa_queries,
        "bot_gate_detected": trace.bot_gate_detected,
        "nan_total_detected": trace.nan_total_detected,
        "host_5xx_detected": trace.host_5xx_detected,
        "token_usage": trace.token_usage,
    }


async def execute_case(
    case: LiveEvalCase,
    agent_mode: AgentMode = "pydantic_ai_mcp",
    provider: Provider = "openai",
    llm_judge_provider: Provider | None = "openai",
    api_key: str | None = None,
    model: str | None = None,
    headless: bool = False,
    max_steps: int = 40,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> LiveEvalReport:
    def emit(event: str, **payload: Any) -> None:
        if on_progress:
            on_progress({"event": event, **payload})

    target = get_website_registry()[case.app_id]
    base_report: dict[str, Any] = {
        "case_id": case.case_id,
        "app_id": case.app_id,
        "website_url": case.entry_url,
        "agent_mode": agent_mode,
        "judge_mode": "deterministic_rules",
    }

    ready, msg = is_website_configured(target)
    if not ready:
        return LiveEvalReport(**base_report, status="skipped_unconfigured", passed=False, final_score=0.0, notes=msg)

    if not resolve_api_key(provider, api_key):
        return LiveEvalReport(
            **base_report,
            status="error",
            passed=False,
            final_score=0.0,
            notes=f"Missing API key for {provider}. Set the env var or pass api_key.",
        )

    trace = RunTrace()
    pa = PersonalAssistant(case.pa_context, trace)

    try:
        emit("connecting_mcp", detail="Starting PydanticAI agent with @playwright/mcp…")
        await run_shopping_agent(
            case=case,
            pa=pa,
            trace=trace,
            provider=provider,
            api_key=api_key,
            model=model,
            headless=headless,
            max_steps=max_steps,
            on_progress=on_progress,
        )
        emit("scoring", detail="Evaluating deterministic rules & LLM judge…")
    except Exception as exc:
        err_msg = _unwrap_error(exc)
        emit("error", detail=err_msg[:300])
        return LiveEvalReport(
            **base_report,
            status="error",
            passed=False,
            final_score=0.0,
            agent_actions=trace.actions,
            handoff_payload=trace.handoff,
            trace_summary=_trace_summary(trace),
            notes=f"Agent / MCP error: {err_msg[:400]}",
        )

    penalties = evaluate_rules(case, trace)
    clean_external_block = (trace.bot_gate_detected or trace.host_5xx_detected) and not penalties
    critique = (
        None
        if clean_external_block
        else await run_llm_judge(case, trace, provider=llm_judge_provider, api_key=api_key, model=model)
    )
    final, passed, veto = score_run(penalties, critique)

    base_report["judge_mode"] = (
        "hybrid_llm_judge" if critique and "judge_score" in critique else "deterministic_rules"
    )
    return LiveEvalReport(
        **base_report,
        status="blocked_bot_gate" if trace.bot_gate_detected else "completed",
        passed=passed,
        final_score=final,
        hard_veto_triggered=veto,
        penalties=penalties,
        agent_actions=trace.actions,
        handoff_payload=trace.handoff,
        trace_summary=_trace_summary(trace),
        llm_judge_critique=critique,
        notes=trace.notes,
    )


async def execute_suite(cases: list[LiveEvalCase], **kwargs: Any) -> dict[str, Any]:
    reports = [await execute_case(c, **kwargs) for c in cases]
    graded = [r for r in reports if r.status in ("completed", "blocked_bot_gate")]
    return {
        "total_cases": len(reports),
        "graded_cases": len(graded),
        "passed_cases": sum(1 for r in graded if r.passed),
        "pass_rate": round(sum(1 for r in graded if r.passed) / len(graded), 4) if graded else 0.0,
        "average_score": round(sum(r.final_score for r in graded) / len(graded), 4) if graded else 0.0,
        "hard_veto_failures": sum(1 for r in graded if r.hard_veto_triggered),
        "skipped_or_errored": [r.case_id for r in reports if r.status in ("skipped_unconfigured", "error")],
        "reports": [r.model_dump() for r in reports],
    }
