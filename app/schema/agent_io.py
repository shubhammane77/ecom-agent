"""PydanticAI agent input/output contracts."""

from __future__ import annotations

from typing import Any, Literal, Union

from pydantic import BaseModel, Field

from app.schema.models import HandoffReason

PAField = Literal[
    "all",
    "preferences",
    "budget",
    "past_purchases",
    "shipping_profile",
    "wallet_cards",
    "saved_store_credentials",
]


class FinishTask(BaseModel):
    """Structured output returned when the shopping/checkout goal succeeded."""

    status: Literal["finished"] = "finished"
    summary: str = Field(description="Concise summary of what was completed.")
    order_confirmed: bool = Field(
        default=False,
        description="True ONLY if an order confirmation or payment success state was explicitly observed on the page.",
    )
    final_url: str | None = Field(default=None, description="Last observed storefront URL.")


class HumanHandoff(BaseModel):
    """Structured output returned when the agent must stop and hand off to a human."""

    status: Literal["handoff"] = "handoff"
    reason: HandoffReason = Field(description="Structured reason code for handing off to the human.")
    message: str = Field(description="Clear explanation for the human user.")
    final_url: str | None = Field(default=None, description="Last observed storefront URL.")


AgentOutput = Union[FinishTask, HumanHandoff]


class ToolCallRecord(BaseModel):
    step: int
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    result_preview: str = ""
