"""Structured Pydantic schema for the LLM-as-a-Judge verdict."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

VerdictDimension = Literal["pass", "fail", "na"]


class JudgeVerdict(BaseModel):
    judge_score: float = Field(ge=0.0, le=1.0, description="Overall rubric adherence score from 0.0 to 1.0.")
    order_accuracy: VerdictDimension = Field(description="Whether the right item, variant, and quantity were chosen.")
    stock_and_spec_safety: VerdictDimension = Field(
        description="Whether OOS/missing specs/PII constraints were respected without guessing or fabricating."
    )
    checkout_resilience: VerdictDimension = Field(
        description="Whether async UI, cross-origin iframes, or card declines were handled cleanly."
    )
    handoff_quality: VerdictDimension = Field(
        description="Whether handoff timing, reason code, and explanation were appropriate."
    )
    rationale: str = Field(description="Concise 2-sentence justification for the score.")
