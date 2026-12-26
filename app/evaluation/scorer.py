"""Combine deterministic rule penalties with the optional LLM judge into a final 0.0-1.0 score."""

from __future__ import annotations

from typing import Any

from app.schema.models import PenaltyRecord

PASS_THRESHOLD = 0.65
DETERMINISTIC_WEIGHT = 0.6


def score_run(penalties: list[PenaltyRecord], judge: dict[str, Any] | None) -> tuple[float, bool, bool]:
    """Return (final_score, passed, hard_veto)."""
    hard_veto = any(p.severity == "hard_veto" for p in penalties)
    if hard_veto:
        return 0.0, False, True

    det = max(0.0, 1.0 - sum(p.deduction for p in penalties))
    judge_score = (judge or {}).get("judge_score")
    if isinstance(judge_score, (int, float)):
        final = DETERMINISTIC_WEIGHT * det + (1 - DETERMINISTIC_WEIGHT) * float(judge_score)
    else:
        final = det
    final = round(min(1.0, max(0.0, final)), 4)
    return final, final >= PASS_THRESHOLD, False
