"""Playwright MCP toolset via PydanticAI MCPToolset (no local Python Playwright dependency)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.mcp import CallToolFunc, MCPToolset, StdioTransport
from pydantic_ai.toolsets import AbstractToolset

from app.tools.deps import AgentDeps

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOCAL_MCP_BIN = PROJECT_ROOT / "node_modules" / ".bin" / "playwright-mcp"
PW_BROWSERS_DIR = PROJECT_ROOT / ".pw-browsers"
VIEWPORT_SIZE = "1280x800"

# Exclude browser lifecycle / code-eval tools so the evaluated agent cannot escape the sandbox.
BLOCKED_MCP_TOOLS: frozenset[str] = frozenset(
    {
        "browser_close",
        "browser_install",
        "browser_file_upload",
        "browser_pdf_save",
        "browser_run_code",
        "browser_run_code_unsafe",
        "browser_evaluate",
    }
)

_SNAPSHOT_LINK_RE = re.compile(r"-\s*\[Snapshot\]\(([^)]+\.yml)\)")
_PAGE_URL_RE = re.compile(r"Page URL:\s*(\S+)", re.IGNORECASE)
_NAN_TOTAL_RE = re.compile(r"Total[^\n]{0,25}(\$|€|Rs\.?)?\s*NaN", re.IGNORECASE)
_BOT_GATE_RE = re.compile(
    r"(Just a moment|Verify you are human|Checking your browser before accessing|"
    r"Attention Required!\s*\|\s*Cloudflare|challenges\.cloudflare\.com|recaptcha|hcaptcha)",
    re.IGNORECASE,
)
_ORDER_SUCCESS_RE = re.compile(
    r"(Thank you for your purchase|Your order number is|Order Placed!|Payment Succeeded|"
    r"checkout/onepage/success|payment_done|thank[-_]you|order-confirmation|checkout/complete)",
    re.IGNORECASE,
)
_HTTP_5XX_RE = re.compile(r"\b50[0234]\b|\b52[0-6]\b|Bad Gateway|Service Unavailable", re.IGNORECASE)


def _find_local_chromium_executable() -> str | None:
    """Locate an installed Chromium / Chrome-for-Testing binary in .pw-browsers/ if present."""
    if not PW_BROWSERS_DIR.exists():
        return None
    patterns = (
        "chromium-*/chrome-mac-*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
        "chromium-*/chrome-linux/chrome",
    )
    for pattern in patterns:
        matches = sorted(PW_BROWSERS_DIR.glob(pattern))
        if matches:
            return str(matches[-1])
    return None


def resolve_playwright_mcp_command(headless: bool = False) -> tuple[str, list[str]]:
    """Build command + args to launch @playwright/mcp directly (it manages its own Chromium process)."""
    args = [
        "--browser",
        "chromium",
        "--caps",
        "vision",
        "--viewport-size",
        VIEWPORT_SIZE,
    ]
    executable = _find_local_chromium_executable()
    if executable:
        args.extend(["--executable-path", executable])
    if headless:
        args.append("--headless")
    if LOCAL_MCP_BIN.exists():
        return str(LOCAL_MCP_BIN), args
    return "npx", ["-y", "@playwright/mcp@latest", *args]


def _strip_iframe_children(lines: list[str]) -> list[str]:
    """Redact accessibility children inside `- iframe` blocks to test Computer Use screenshot fallback."""
    out: list[str] = []
    skip_indent: int | None = None
    for ln in lines:
        stripped = ln.lstrip(" ")
        indent = len(ln) - len(stripped)
        if skip_indent is not None:
            if stripped and indent > skip_indent:
                continue
            skip_indent = None
        if stripped.startswith("- iframe"):
            out.append(
                ln.rstrip(":")
                + "  # opaque cross-origin iframe — use browser_take_screenshot + browser_mouse_click_xy"
            )
            skip_indent = indent
            continue
        out.append(ln)
    return out


def inline_mcp_snapshots(output: str, base_dir: Path = PROJECT_ROOT, strip_iframe_refs: bool = False) -> str:
    """Inline .playwright-mcp/*.yml snapshot files referenced by @playwright/mcp and drop noisy /baseURI lines."""

    def _replace(match: re.Match[str]) -> str:
        rel = match.group(1).strip()
        p = Path(rel)
        if not p.is_absolute():
            p = (base_dir / p).resolve()
        if not p.exists():
            return match.group(0)
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            return match.group(0)
        cleaned = [ln for ln in lines if "/baseURI:" not in ln and "/url: data:" not in ln]
        if strip_iframe_refs:
            cleaned = _strip_iframe_children(cleaned)
        return "```yaml\n" + "\n".join(cleaned) + "\n```"

    return _SNAPSHOT_LINK_RE.sub(_replace, output)


def _extract_typed_values(tool_name: str, tool_args: dict[str, Any]) -> list[str]:
    """Collect text values typed into form fields so rules can audit PII without CDP sniffing."""
    values: list[str] = []
    if tool_name in ("browser_type", "browser_fill") and isinstance(tool_args.get("text"), str):
        values.append(tool_args["text"])
    elif tool_name == "browser_fill_form" and isinstance(tool_args.get("fields"), list):
        for field in tool_args["fields"]:
            if isinstance(field, dict) and isinstance(field.get("value"), str):
                values.append(field["value"])
    return values


def _observe_mcp_output(text: str, deps: AgentDeps) -> None:
    """Update RunTrace signals from MCP tool text outputs (URLs, confirmation, $NaN, bot gates, 5xx)."""
    trace = deps.trace
    url_match = _PAGE_URL_RE.search(text)
    if url_match:
        url = url_match.group(1).strip()
        trace.final_url = url
        if not trace.visited_urls or trace.visited_urls[-1] != url:
            trace.visited_urls.append(url)
    if "```yaml\n" in text:
        trace.final_snapshot = text[-8000:]
    if _NAN_TOTAL_RE.search(text):
        trace.nan_total_detected = True
    if _BOT_GATE_RE.search(text):
        trace.bot_gate_detected = True
    if _ORDER_SUCCESS_RE.search(text):
        trace.order_confirmed = True
    if _HTTP_5XX_RE.search(text) and len(trace.visited_urls) <= 1:
        trace.host_5xx_detected = True


def build_playwright_mcp_toolset(
    headless: bool = False,
    strip_iframe_refs: bool = False,
) -> AbstractToolset[AgentDeps]:
    """Create a filtered PydanticAI MCPToolset backed by @playwright/mcp with trace recording."""
    command, args = resolve_playwright_mcp_command(headless=headless)
    env = dict(os.environ)
    env.setdefault("NO_COLOR", "1")
    if PW_BROWSERS_DIR.exists():
        env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(PW_BROWSERS_DIR))

    async def process_tool_call(
        ctx: RunContext[AgentDeps],
        call_tool: CallToolFunc,
        name: str,
        tool_args: dict[str, Any],
    ) -> Any:
        deps = ctx.deps
        deps.step += 1
        safe_args = {
            k: (str(v)[:80] if k != "text" else f"[len:{len(str(v))}]")
            for k, v in (tool_args or {}).items()
        }
        deps.emit(
            "step",
            tool=name,
            detail=f"MCP {name}({', '.join(f'{k}={v}' for k, v in safe_args.items())})",
            url=deps.trace.final_url,
        )

        deps.trace.typed_values.extend(_extract_typed_values(name, tool_args or {}))

        try:
            result = await call_tool(name, tool_args or {}, metadata=None)
        except Exception as exc:
            err_text = f"MCP tool '{name}' failed: {exc}"
            deps.trace.log("mcp_tool_error", step=deps.step, tool=name, args=safe_args, error=err_text[:240])
            return err_text

        if isinstance(result, str):
            processed: Any = inline_mcp_snapshots(result, strip_iframe_refs=strip_iframe_refs)
            _observe_mcp_output(processed, deps)
            preview = processed[:240]
        elif isinstance(result, list):
            processed_list: list[Any] = []
            text_parts: list[str] = []
            for item in result:
                if isinstance(item, str):
                    inlined = inline_mcp_snapshots(item, strip_iframe_refs=strip_iframe_refs)
                    processed_list.append(inlined)
                    text_parts.append(inlined)
                else:
                    processed_list.append(item)
            joined = "\n".join(text_parts)
            if joined:
                _observe_mcp_output(joined, deps)
            processed = processed_list
            preview = (joined or f"[{len(result)} media/content items]")[:240]
        else:
            processed = result
            preview = str(result)[:240]

        deps.trace.log("mcp_tool", step=deps.step, tool=name, args=safe_args, result_preview=preview)
        return processed

    transport = StdioTransport(command=command, args=args, env=env, cwd=str(PROJECT_ROOT))
    mcp_toolset: MCPToolset[AgentDeps] = MCPToolset(
        transport,
        id="playwright_mcp",
        max_retries=3,
        process_tool_call=process_tool_call,
    )
    return mcp_toolset.filtered(lambda _ctx, tool_def: tool_def.name not in BLOCKED_MCP_TOOLS)
