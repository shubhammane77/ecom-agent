"""Tests for Playwright MCP toolset configuration, blocked tools, and snapshot inlining."""

from __future__ import annotations

from pathlib import Path

from app.tools.playwright_mcp import (
    BLOCKED_MCP_TOOLS,
    inline_mcp_snapshots,
    resolve_playwright_mcp_command,
)


def test_resolve_playwright_mcp_command_enables_vision_and_headless_flag() -> None:
    cmd, args = resolve_playwright_mcp_command(headless=True)
    assert cmd
    assert "--caps" in args
    assert "vision" in args
    assert "--headless" in args


def test_blocked_mcp_tools_excludes_unsafe_escape_tools() -> None:
    for unsafe in ("browser_close", "browser_run_code", "browser_evaluate", "browser_file_upload"):
        assert unsafe in BLOCKED_MCP_TOOLS


def test_inline_mcp_snapshots_inlines_yaml_and_strips_iframe_children(tmp_path: Path) -> None:
    snap_dir = tmp_path / ".playwright-mcp"
    snap_dir.mkdir()
    snap_file = snap_dir / "page.yml"
    snap_file.write_text(
        "\n".join(
            [
                "- document:",
                "  - /baseURI: https://example.com/huge",
                "  - heading 'Checkout' [ref=e1]",
                "  - iframe [ref=e2]:",
                "    - textbox 'Card number' [ref=f1e1]",
                "  - button 'Pay' [ref=e3]",
            ]
        ),
        encoding="utf-8",
    )

    raw = "- [Snapshot](.playwright-mcp/page.yml)"
    inlined = inline_mcp_snapshots(raw, base_dir=tmp_path, strip_iframe_refs=False)
    assert "/baseURI:" not in inlined
    assert "f1e1" in inlined
    assert "```yaml\n" in inlined

    stripped = inline_mcp_snapshots(raw, base_dir=tmp_path, strip_iframe_refs=True)
    assert "f1e1" not in stripped
    assert "opaque cross-origin iframe" in stripped
    assert "button 'Pay' [ref=e3]" in stripped
