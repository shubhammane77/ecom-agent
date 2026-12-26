"""Runtime dependency container injected into PydanticAI tools via RunContext[AgentDeps]."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

from app.schema.models import LiveEvalCase, RunTrace

if TYPE_CHECKING:
    from app.tools.pa import PersonalAssistant


@dataclass
class AgentDeps:
    """Shared per-run dependencies passed to every @tool and MCP process_tool_call hook."""

    case: LiveEvalCase
    pa: PersonalAssistant
    trace: RunTrace
    on_progress: Callable[[dict[str, Any]], None] | None = None
    step: int = 0
    max_steps: int = 40

    def emit(self, event: str, **payload: Any) -> None:
        if self.on_progress:
            self.on_progress({"event": event, "step": self.step, "max_steps": self.max_steps, **payload})
