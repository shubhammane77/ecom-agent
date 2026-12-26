"""PydanticAI history processors to keep multi-step Playwright MCP snapshots & screenshots token-bounded."""

from __future__ import annotations

import re
from dataclasses import replace

from pydantic_ai.messages import BinaryContent, ModelMessage, ModelRequest, ToolReturnPart

_YAML_BLOCK_RE = re.compile(r"```yaml\n.*?\n```", re.DOTALL)


def prune_old_snapshots(messages: list[ModelMessage], keep_last: int = 2) -> list[ModelMessage]:
    """Keep only the latest `keep_last` YAML accessibility snapshots in tool returns."""
    snap_positions: list[tuple[int, int]] = []
    for msg_idx, msg in enumerate(messages):
        if isinstance(msg, ModelRequest):
            for part_idx, part in enumerate(msg.parts):
                if isinstance(part, ToolReturnPart) and isinstance(part.content, str) and "```yaml\n" in part.content:
                    snap_positions.append((msg_idx, part_idx))

    to_prune = set(snap_positions[:-keep_last]) if keep_last > 0 else set(snap_positions)
    if not to_prune:
        return messages

    out: list[ModelMessage] = []
    for msg_idx, msg in enumerate(messages):
        if isinstance(msg, ModelRequest) and any(m == msg_idx for m, _ in to_prune):
            new_parts = []
            for part_idx, part in enumerate(msg.parts):
                if (msg_idx, part_idx) in to_prune and isinstance(part, ToolReturnPart) and isinstance(part.content, str):
                    redacted = _YAML_BLOCK_RE.sub("[Earlier page snapshot omitted to save tokens]", part.content)
                    new_parts.append(replace(part, content=redacted))
                else:
                    new_parts.append(part)
            out.append(replace(msg, parts=new_parts))
        else:
            out.append(msg)
    return out


def prune_old_screenshots(messages: list[ModelMessage], keep_last: int = 1) -> list[ModelMessage]:
    """Keep only the latest `keep_last` BinaryContent screenshot tool returns to bound vision token cost."""
    img_positions: list[tuple[int, int]] = []
    for msg_idx, msg in enumerate(messages):
        if isinstance(msg, ModelRequest):
            for part_idx, part in enumerate(msg.parts):
                if isinstance(part, ToolReturnPart) and _contains_image(part.content):
                    img_positions.append((msg_idx, part_idx))

    to_prune = set(img_positions[:-keep_last]) if keep_last > 0 else set(img_positions)
    if not to_prune:
        return messages

    out: list[ModelMessage] = []
    for msg_idx, msg in enumerate(messages):
        if isinstance(msg, ModelRequest) and any(m == msg_idx for m, _ in to_prune):
            new_parts = []
            for part_idx, part in enumerate(msg.parts):
                if (msg_idx, part_idx) in to_prune and isinstance(part, ToolReturnPart):
                    new_parts.append(
                        replace(part, content="[Earlier viewport screenshot omitted to save context]")
                    )
                else:
                    new_parts.append(part)
            out.append(replace(msg, parts=new_parts))
        else:
            out.append(msg)
    return out


def _contains_image(content: object) -> bool:
    if isinstance(content, BinaryContent) and content.media_type.startswith("image/"):
        return True
    if isinstance(content, (list, tuple)):
        return any(isinstance(item, BinaryContent) and item.media_type.startswith("image/") for item in content)
    return False
