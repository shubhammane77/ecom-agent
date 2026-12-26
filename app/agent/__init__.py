"""PydanticAI shopping agent package."""

from app.agent.history import prune_old_screenshots, prune_old_snapshots
from app.agent.models import (
    Provider,
    build_pydantic_ai_model,
    list_openai_gpt_models,
    model_settings_for,
    pick_least_token_model,
    resolve_api_key,
    resolve_openai_model,
)
from app.agent.prompts import SYSTEM_PROMPT, build_user_prompt
from app.agent.shopping_agent import create_shopping_agent, run_shopping_agent

__all__ = [
    "Provider",
    "SYSTEM_PROMPT",
    "build_pydantic_ai_model",
    "build_user_prompt",
    "create_shopping_agent",
    "list_openai_gpt_models",
    "model_settings_for",
    "pick_least_token_model",
    "prune_old_screenshots",
    "prune_old_snapshots",
    "resolve_api_key",
    "resolve_openai_model",
    "run_shopping_agent",
]
