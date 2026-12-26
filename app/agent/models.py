"""LLM model discovery and PydanticAI model factory (OpenAI & Google Gemini)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from pydantic_ai.models import Model
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.providers.openai import OpenAIProvider

Provider = Literal["openai", "gemini"]
_DOTENV_PATH = Path(__file__).resolve().parents[2] / ".env"

EFFICIENCY_RANKED_OPENAI_MODELS: tuple[str, ...] = (
    "gpt-6-luna",
    "gpt-4o-mini",
    "gpt-5.4-nano",
    "gpt-4.1-mini",
    "gpt-5.4-mini",
    "gpt-6.1-terra",
    "gpt-4o",
    "gpt-6.2-sol",
    "gpt-6.3-astra",
)

_EXCLUDED_MODEL_MARKERS = (
    "realtime",
    "audio",
    "transcribe",
    "tts",
    "image",
    "instruct",
    "embedding",
    "moderation",
    "search-preview",
)


def _load_dotenv_if_present() -> None:
    if not _DOTENV_PATH.exists():
        return
    for raw in _DOTENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def resolve_api_key(provider: Provider, api_key: str | None = None) -> str | None:
    if api_key:
        return api_key
    _load_dotenv_if_present()
    if provider == "gemini":
        return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    return os.getenv("OPENAI_API_KEY")


def pick_least_token_model(available_ids: list[str]) -> str:
    """Choose the lowest-token/cost GPT model present in `available_ids`."""
    available_set = set(available_ids)
    for candidate in EFFICIENCY_RANKED_OPENAI_MODELS:
        if candidate in available_set:
            return candidate
    for candidate in EFFICIENCY_RANKED_OPENAI_MODELS:
        matches = sorted(m for m in available_ids if m.startswith(f"{candidate}-"))
        if matches:
            return matches[-1]
    return available_ids[0] if available_ids else "gpt-4o-mini"


def list_openai_gpt_models(api_key: str | None = None) -> dict[str, Any]:
    """Query OpenAI's /v1/models API live and return available GPT models + recommended pick."""
    key = resolve_api_key("openai", api_key)
    if not key:
        raise RuntimeError("Missing OpenAI API key (pass api_key or set OPENAI_API_KEY).")

    from openai import OpenAI

    client = OpenAI(api_key=key)
    raw = client.models.list()
    gpt_models = sorted(
        m.id
        for m in raw.data
        if m.id.startswith("gpt-") and not any(bad in m.id.lower() for bad in _EXCLUDED_MODEL_MARKERS)
    )
    return {"available_models": gpt_models, "recommended_model": pick_least_token_model(gpt_models)}


def resolve_openai_model(api_key: str | None = None, requested_model: str | None = None) -> str:
    """Resolve 'auto' / None to the least token-consuming GPT model available on the user's API key."""
    if requested_model and requested_model != "auto":
        return requested_model
    env_model = os.getenv("OPENAI_MODEL")
    if env_model and env_model != "auto":
        return env_model
    try:
        return list_openai_gpt_models(api_key=api_key)["recommended_model"]
    except Exception:
        return "gpt-4o-mini"


def model_settings_for(model_name: str) -> OpenAIChatModelSettings | None:
    """GPT-6 / GPT-5.6 models require reasoning_effort='none' when using function tools."""
    if model_name.lower().startswith(("gpt-6", "gpt-5.6")):
        return OpenAIChatModelSettings(openai_reasoning_effort="none")
    return None


def build_pydantic_ai_model(
    provider: Provider = "openai",
    model: str | None = None,
    api_key: str | None = None,
) -> tuple[Model, str]:
    """Instantiate a PydanticAI Model (OpenAI or Gemini) and return (model_obj, chosen_model_name)."""
    key = resolve_api_key(provider, api_key)
    if not key:
        raise RuntimeError(f"Missing API key for {provider} (pass api_key or set env var).")

    if provider == "gemini":
        chosen = model if (model and model != "auto") else os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        return GoogleModel(chosen, provider=GoogleProvider(api_key=key)), chosen

    chosen = resolve_openai_model(api_key=key, requested_model=model)
    return OpenAIChatModel(chosen, provider=OpenAIProvider(api_key=key)), chosen
