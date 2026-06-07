#!/usr/bin/env python3
"""Vapi webhook for inbound calls: tool calls + end-of-call reports → local store (+ optional email/Notion)."""

from __future__ import annotations

import json
import os
import re
import smtplib
import sys
from datetime import datetime, timezone
from email.mime.text import MIMEText
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from integrations.notion_client import create_call_message_page  # noqa: E402

MESSAGES_DIR = ROOT / "data" / "messages"
MESSAGES_DIR.mkdir(parents=True, exist_ok=True)

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
app = FastAPI(title="Venkat Call Agent Webhook")


def verify_secret(x_vapi_secret: str | None) -> None:
    if WEBHOOK_SECRET and x_vapi_secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


def save_message(record: dict) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    call_id = re.sub(r"[^\w-]", "_", str(record.get("call_id", "unknown")))[:40]
    path = MESSAGES_DIR / f"{ts}_{call_id}.json"
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return path


def maybe_email(record: dict) -> None:
    to_addr = os.getenv("NOTIFY_EMAIL", "").strip()
    if not to_addr:
        return
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    if not all([host, user, password]):
        return

    body = (
        f"New message for Venkat\n\n"
        f"From: {record.get('caller_name', '?')}\n"
        f"Callback: {record.get('callback_number', '?')}\n"
        f"Urgent: {record.get('urgent', False)}\n\n"
        f"{record.get('message', '')}\n\n"
        f"---\nTranscript excerpt:\n{record.get('transcript_excerpt', '(none)')}\n"
    )
    msg = MIMEText(body)
    msg["Subject"] = f"[Venkat Agent] Message from {record.get('caller_name', 'caller')}"
    msg["From"] = user
    msg["To"] = to_addr

    port = int(os.getenv("SMTP_PORT", "587"))
    with smtplib.SMTP(host, port) as smtp:
        smtp.starttls()
        smtp.login(user, password)
        smtp.send_message(msg)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/webhook")
async def vapi_webhook(
    request: Request,
    x_vapi_secret: str | None = Header(default=None, alias="x-vapi-secret"),
) -> dict:
    verify_secret(x_vapi_secret)
    payload = await request.json()
    message_type = payload.get("message", {}).get("type") or payload.get("type")

    if message_type == "tool-calls":
        return await handle_tool_calls(payload)

    if message_type == "end-of-call-report":
        return handle_end_of_call(payload)

    return {"received": True, "type": message_type}


async def handle_tool_calls(payload: dict) -> dict:
    """Respond to submit_message tool invocations during the call."""
    message = payload.get("message", payload)
    tool_calls = message.get("toolCallList") or message.get("toolCalls") or []

    results = []
    for tc in tool_calls:
        fn = tc.get("function") or {}
        name = fn.get("name") or tc.get("name")
        if name != "submit_message":
            continue

        args_raw = fn.get("arguments") or tc.get("arguments") or "{}"
        if isinstance(args_raw, str):
            args = json.loads(args_raw)
        else:
            args = args_raw

        call_id = message.get("call", {}).get("id") or payload.get("call", {}).get("id")
        record = {
            "source": "tool-call",
            "call_id": call_id,
            "received_at": datetime.now(timezone.utc).isoformat(),
            **args,
        }
        path = save_message(record)
        maybe_email(record)
        notion_url = create_call_message_page(record)
        result = f"Message saved for Venkat. Reference: {path.name}"
        if notion_url:
            result += f" Notion: {notion_url}"

        tool_call_id = tc.get("id") or tc.get("toolCallId")
        results.append(
            {
                "toolCallId": tool_call_id,
                "result": result,
            }
        )

    return {"results": results}


def handle_end_of_call(payload: dict) -> dict:
    """Store full transcript when the call ends (backup if tool was not called)."""
    message = payload.get("message", payload)
    call = message.get("call", {})
    call_id = call.get("id")
    transcript = message.get("transcript") or message.get("artifact", {}).get("transcript")

    record = {
        "source": "end-of-call-report",
        "call_id": call_id,
        "received_at": datetime.now(timezone.utc).isoformat(),
        "ended_reason": message.get("endedReason"),
        "transcript": transcript,
        "summary": message.get("analysis", {}).get("summary"),
    }
    save_message(record)
    return {"saved": True}


@app.post("/webhook/tool")
async def vapi_tool_server(request: Request) -> dict:
    """Dedicated URL for the submit_message tool (server field on the tool)."""
    return await vapi_webhook(request)


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("WEBHOOK_PORT", "8787"))
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
