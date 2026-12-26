"""JSON API for websites, cases, OpenAI model discovery, and live evaluation runs."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.agent.models import Provider, list_openai_gpt_models, resolve_api_key
from app.evaluation.loader import get_live_case_by_id, get_live_eval_cases
from app.evaluation.runner import execute_case, execute_suite
from app.evaluation.websites import get_website_registry, is_website_configured
from app.schema.models import AgentMode, LiveEvalCase, LiveEvalReport

router = APIRouter(prefix="/api")
RUN_HISTORY: dict[str, dict[str, Any]] = {}
RUN_TASKS: dict[str, asyncio.Task[Any]] = {}
SCREENSHOT_DIR = Path(__file__).resolve().parents[2] / "data" / "live_screenshots"


class OpenAIModelsRequest(BaseModel):
    api_key: str | None = None


class RunOptions(BaseModel):
    agent_mode: AgentMode = "pydantic_ai_mcp"
    provider: Provider = "openai"
    llm_judge_provider: Provider | None = "openai"
    api_key: str | None = None
    model: str | None = "auto"
    headless: bool = False
    max_steps: int = 40

    def executor_kwargs(self) -> dict[str, Any]:
        return self.model_dump()


class RunCaseRequest(RunOptions):
    case_id: str


class RunSuiteRequest(RunOptions):
    app_id: str | None = None
    category: str | None = None


@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "websites": list(get_website_registry().keys()),
        "live_cases": len(get_live_eval_cases()),
        "openai_key_configured": bool(resolve_api_key("openai")),
    }


@router.post("/openai/models")
def openai_models(req: OpenAIModelsRequest) -> dict[str, Any]:
    try:
        return list_openai_gpt_models(api_key=req.api_key)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/websites")
def list_websites() -> dict[str, Any]:
    out = []
    for target in get_website_registry().values():
        ready, note = is_website_configured(target)
        out.append({**target.model_dump(), "configured": ready, "status_note": note})
    return {"websites": out}


@router.get("/cases", response_model=list[LiveEvalCase])
def list_cases(app_id: str | None = None, category: str | None = None) -> list[LiveEvalCase]:
    cases = get_live_eval_cases()
    if app_id:
        cases = [c for c in cases if c.app_id == app_id]
    if category:
        cases = [c for c in cases if c.category == category]
    return cases


@router.post("/run", response_model=LiveEvalReport)
async def run_case(req: RunCaseRequest) -> LiveEvalReport:
    case = get_live_case_by_id(req.case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{req.case_id}' not found.")
    opts = req.executor_kwargs()
    opts.pop("case_id")
    report = await execute_case(case, **opts)
    RUN_HISTORY[f"run_{uuid4().hex[:8]}"] = report.model_dump()
    return report


@router.post("/run-async")
async def run_case_async(req: RunCaseRequest) -> dict[str, Any]:
    """Start a live case in the background and return a run_id for real-time progress polling."""
    case = get_live_case_by_id(req.case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{req.case_id}' not found.")

    if not resolve_api_key(req.provider, req.api_key):
        raise HTTPException(
            status_code=400,
            detail=f"Missing API key for {req.provider}. Paste a key in the toolbar or set env var in .env.",
        )

    run_id = f"run_{uuid4().hex[:8]}"
    started_at = time.time()
    state: dict[str, Any] = {
        "run_id": run_id,
        "case_id": case.case_id,
        "status": "running",
        "started_at": started_at,
        "elapsed_seconds": 0.0,
        "current_step": 0,
        "max_steps": req.max_steps,
        "model": req.model or "auto",
        "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "current_detail": "Starting evaluation…",
        "events": [],
        "report": None,
    }
    RUN_HISTORY[run_id] = state

    def on_progress(ev: dict[str, Any]) -> None:
        state["elapsed_seconds"] = round(time.time() - started_at, 1)
        if "step" in ev:
            state["current_step"] = ev["step"]
        if "model" in ev:
            state["model"] = ev["model"]
        if "token_usage" in ev:
            state["token_usage"] = ev["token_usage"]
        if "detail" in ev:
            state["current_detail"] = ev["detail"]
        state["events"].append({"t": state["elapsed_seconds"], **ev})
        if len(state["events"]) > 80:
            state["events"] = state["events"][-80:]

    opts = req.executor_kwargs()
    opts.pop("case_id")

    async def _worker() -> None:
        try:
            report = await execute_case(case, on_progress=on_progress, **opts)
            state["elapsed_seconds"] = round(time.time() - started_at, 1)
            state["report"] = report.model_dump()
            state["status"] = report.status
            state["current_detail"] = report.notes or f"Finished ({report.status})"
        except asyncio.CancelledError:
            state["elapsed_seconds"] = round(time.time() - started_at, 1)
            state["status"] = "stopped"
            state["current_detail"] = "Stopped by user."
            state["events"].append({"t": state["elapsed_seconds"], "event": "stopped", "detail": "Stopped by user."})
            raise
        except Exception as exc:
            state["elapsed_seconds"] = round(time.time() - started_at, 1)
            state["status"] = "error"
            state["current_detail"] = str(exc)[:300]
        finally:
            RUN_TASKS.pop(run_id, None)

    RUN_TASKS[run_id] = asyncio.create_task(_worker())
    return {"run_id": run_id, "case_id": case.case_id, "status": "running"}


@router.post("/runs/{run_id}/stop")
def stop_run(run_id: str) -> dict[str, Any]:
    if run_id not in RUN_HISTORY:
        raise HTTPException(status_code=404, detail="Run not found.")
    task = RUN_TASKS.get(run_id)
    if task and not task.done():
        task.cancel()
        RUN_HISTORY[run_id]["status"] = "stopped"
        RUN_HISTORY[run_id]["current_detail"] = "Stopping run…"
        return {"run_id": run_id, "status": "stopping"}
    return {"run_id": run_id, "status": RUN_HISTORY[run_id].get("status", "finished")}


@router.post("/run-suite")
async def run_suite(req: RunSuiteRequest) -> dict[str, Any]:
    cases = list_cases(app_id=req.app_id, category=req.category)
    if not cases:
        raise HTTPException(status_code=404, detail="No cases match the filter.")
    opts = req.executor_kwargs()
    opts.pop("app_id")
    opts.pop("category")
    summary = await execute_suite(cases, **opts)
    run_id = f"suite_{uuid4().hex[:8]}"
    summary["run_id"] = run_id
    RUN_HISTORY[run_id] = summary
    return summary


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    if run_id not in RUN_HISTORY:
        raise HTTPException(status_code=404, detail="Run not found.")
    entry = RUN_HISTORY[run_id]
    if entry.get("status") == "running" and "started_at" in entry:
        entry["elapsed_seconds"] = round(time.time() - entry["started_at"], 1)
    return entry


@router.get("/screenshots/{filename}")
def get_screenshot(filename: str) -> FileResponse:
    path = (SCREENSHOT_DIR / filename).resolve()
    if path.parent != SCREENSHOT_DIR.resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="Screenshot not found.")
    return FileResponse(str(path), media_type="image/png")
