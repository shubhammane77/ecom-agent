"""FastAPI entrypoint for the E-Commerce Agent Evaluation service."""

from __future__ import annotations

from fastapi import FastAPI

from app.api import api_router, dashboard_router

app = FastAPI(
    title="E-Commerce Agent Evaluation (PydanticAI + MCP)",
    version="0.3.0",
    description=(
        "Evaluates PA-driven PydanticAI shopping agents over @playwright/mcp on real storefronts "
        "and payment sandboxes using deterministic rules and a structured PydanticAI LLM-as-a-Judge."
    ),
)
app.include_router(api_router)
app.include_router(dashboard_router)
