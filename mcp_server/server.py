#!/usr/bin/env python3
"""Cursor MCP server: inspect call messages and agent prompts for Venkat's call agent."""

from __future__ import annotations

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
MESSAGES_DIR = ROOT / "data" / "messages"
PROMPTS_DIR = ROOT / "prompts"

mcp = FastMCP("venkat-call-agent")


@mcp.tool()
def list_call_messages(limit: int = 10) -> str:
    """List recent saved call messages (newest first)."""
    limit = max(1, min(limit, 50))
    files = sorted(MESSAGES_DIR.glob("*.json"), reverse=True)[:limit]
    if not files:
        return "No messages yet. Run the webhook and place a test call."

    lines = []
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            lines.append(f"- {path.name}: (invalid JSON)")
            continue
        caller = data.get("caller_name", "—")
        msg = (data.get("message") or data.get("summary") or "")[:80]
        lines.append(f"- {path.name}: caller={caller!r} preview={msg!r}")
    return "\n".join(lines)


@mcp.tool()
def get_call_message(filename: str) -> str:
    """Return full JSON for one message file (e.g. 20250101T120000Z_call.json)."""
    safe = Path(filename).name
    path = MESSAGES_DIR / safe
    if not path.is_file():
        return f"Not found: {safe}. Use list_call_messages for available files."
    return path.read_text(encoding="utf-8")


@mcp.tool()
def read_agent_prompt(which: str = "system") -> str:
    """Read agent prompts: which is 'system', 'first', or 'all'."""
    system_path = PROMPTS_DIR / "system.md"
    first_path = PROMPTS_DIR / "first-message.txt"
    if which == "first":
        return first_path.read_text(encoding="utf-8")
    if which == "system":
        return system_path.read_text(encoding="utf-8")
    return (
        f"=== first-message.txt ===\n{first_path.read_text(encoding='utf-8')}\n\n"
        f"=== system.md ===\n{system_path.read_text(encoding='utf-8')}"
    )


if __name__ == "__main__":
    mcp.run()
