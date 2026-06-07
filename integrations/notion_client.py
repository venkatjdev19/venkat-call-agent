"""Optional Notion sync for call messages (uses integration token, not Cursor MCP)."""

from __future__ import annotations

import os
from typing import Any

import httpx

NOTION_VERSION = "2022-06-28"


def notion_enabled() -> bool:
    return bool(
        os.getenv("NOTION_API_KEY", "").strip()
        and os.getenv("NOTION_DATABASE_ID", "").strip()
    )


def create_call_message_page(record: dict) -> str | None:
    """Create a Notion database row. Returns page URL or None if skipped/failed."""
    token = os.getenv("NOTION_API_KEY", "").strip()
    database_id = os.getenv("NOTION_DATABASE_ID", "").strip()
    if not token or not database_id:
        return None

    title = _title_for(record)
    properties: dict[str, Any] = {
        "Name": {"title": [{"text": {"content": title[:2000]}}]},
    }

    caller = record.get("caller_name")
    if caller:
        properties["Caller"] = {"rich_text": [{"text": {"content": str(caller)[:2000]}}]}

    callback = record.get("callback_number")
    if callback:
        properties["Callback"] = {
            "rich_text": [{"text": {"content": str(callback)[:2000]}}],
        }

    message = record.get("message")
    if message:
        properties["Message"] = {
            "rich_text": [{"text": {"content": str(message)[:2000]}}],
        }

    urgent = record.get("urgent")
    if urgent is not None and _db_has_property(token, database_id, "Urgent"):
        properties["Urgent"] = {"checkbox": bool(urgent)}

    payload = {"parent": {"database_id": database_id}, "properties": properties}

    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=30) as client:
            r = client.post(
                "https://api.notion.com/v1/pages",
                headers=headers,
                json=payload,
            )
            if r.status_code >= 400:
                return None
            data = r.json()
            return data.get("url")
    except httpx.HTTPError:
        return None


def _title_for(record: dict) -> str:
    name = record.get("caller_name") or "Unknown caller"
    source = record.get("source", "call")
    return f"{name} ({source})"


def _db_has_property(token: str, database_id: str, prop_name: str) -> bool:
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
    }
    try:
        with httpx.Client(timeout=15) as client:
            r = client.get(
                f"https://api.notion.com/v1/databases/{database_id}",
                headers=headers,
            )
            if r.status_code >= 400:
                return False
            props = r.json().get("properties", {})
            return prop_name in props
    except httpx.HTTPError:
        return False
