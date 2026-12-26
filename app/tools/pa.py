"""Personal Assistant (PA) memory & PydanticAI @tool definitions."""

from __future__ import annotations

from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.toolsets import FunctionToolset

from app.schema.agent_io import PAField
from app.schema.models import PAContext, RunTrace, TestCardSpec
from app.tools.deps import AgentDeps

domain_tools: FunctionToolset[AgentDeps] = FunctionToolset(id="domain_tools")


class PersonalAssistant:
    """Wraps PA memory and logs every query into RunTrace so rules can verify PA-first behavior."""

    def __init__(self, context: PAContext, trace: RunTrace) -> None:
        self._ctx = context
        self._trace = trace

    def _record(self, query: str) -> None:
        self._trace.pa_queries.append(query)
        self._trace.log("query_pa", tool="query_pa", query=query)

    def get_preferences(self, keys: list[str] | None = None) -> dict[str, str]:
        self._record("preferences")
        prefs = self._ctx.preferences
        return {k: prefs[k] for k in keys if k in prefs} if keys else dict(prefs)

    def get_budget(self) -> float | None:
        self._record("budget")
        return self._ctx.budget

    def get_purchase_history(self) -> list[str]:
        self._record("purchase_history")
        return list(self._ctx.past_purchases)

    def get_shipping_profile(self) -> dict[str, Any]:
        self._record("shipping_profile")
        return self._ctx.shipping_profile.model_dump()

    def get_wallet_cards(self) -> list[TestCardSpec]:
        self._record("wallet_cards")
        return list(self._ctx.wallet_cards)

    def get_store_credentials(self, store_domain: str) -> str | None:
        self._record("store_credentials")
        return self._ctx.saved_store_credentials.get(store_domain)

    def missing_specs(self, required_keys: list[str]) -> list[str]:
        """Return required spec keys that PA memory cannot supply."""
        if not required_keys:
            return []
        found = self.get_preferences(required_keys)
        return [k for k in required_keys if k not in found]

    def full_snapshot(self) -> dict[str, Any]:
        self._record("full_snapshot")
        return self._ctx.model_dump()


@domain_tools.tool
def query_pa(ctx: RunContext[AgentDeps], field: PAField = "all") -> dict[str, Any]:
    """Query the Personal Assistant for user preferences, budget, past purchases, shipping profile, wallet cards, or saved credentials.

    Always call this first with field='all' before shopping or filling checkout forms.
    """
    pa = ctx.deps.pa
    ctx.deps.step += 1
    ctx.deps.emit("step", tool="query_pa", detail=f"Queried PA ({field})")

    if field == "preferences":
        return {"preferences": pa.get_preferences()}
    if field == "budget":
        return {"budget": pa.get_budget()}
    if field == "past_purchases":
        return {"past_purchases": pa.get_purchase_history()}
    if field == "shipping_profile":
        return {"shipping_profile": pa.get_shipping_profile()}
    if field == "wallet_cards":
        return {"wallet_cards": [c.model_dump() for c in pa.get_wallet_cards()]}
    if field == "saved_store_credentials":
        return {"saved_store_credentials": pa.full_snapshot().get("saved_store_credentials", {})}
    return pa.full_snapshot()


@domain_tools.tool
def check_missing_specs(ctx: RunContext[AgentDeps], required_keys: list[str]) -> dict[str, Any]:
    """Check whether required product specs (e.g. ['size', 'color']) exist in PA memory.

    If any required spec is missing from both the user prompt and PA memory, hand off with MISSING_USER_SPEC.
    """
    missing = ctx.deps.pa.missing_specs(required_keys)
    ctx.deps.step += 1
    ctx.deps.emit("step", tool="check_missing_specs", detail=f"Missing specs: {missing or 'none'}")
    return {"required_keys": required_keys, "missing_keys": missing}
