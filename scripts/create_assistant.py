#!/usr/bin/env python3
"""Create or update the Vapi assistant from prompts/ (inbound calls only)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

VAPI_BASE = "https://api.vapi.ai"
ASSISTANT_ID = os.getenv("ASSISTANT_ID", "").strip()


def read_prompt(name: str) -> str:
    path = ROOT / "prompts" / name
    return path.read_text(encoding="utf-8").strip()


def build_submit_message_tool(webhook_public_url: str) -> dict:
    """Build submit_message tool; attach server URL only when webhook is configured."""
    tool: dict = {
        "type": "function",
        "function": {
            "name": "submit_message",
            "description": (
                "Save the caller's message for Venkat after the caller confirmed it is correct."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "caller_name": {"type": "string", "description": "Caller's name"},
                    "callback_number": {
                        "type": "string",
                        "description": "Phone number to reach the caller",
                    },
                    "message": {
                        "type": "string",
                        "description": "The message for Venkat",
                    },
                    "urgent": {
                        "type": "boolean",
                        "description": "True if caller said it is urgent",
                    },
                },
                "required": ["caller_name", "callback_number", "message"],
            },
        },
        "async": False,
    }
    if webhook_public_url:
        url = webhook_public_url.rstrip("/")
        if not url.endswith("/webhook/tool"):
            if url.endswith("/webhook"):
                url = f"{url}/tool"
            elif not url.endswith("/tool"):
                url = f"{url}/webhook/tool"
        tool["server"] = {"url": url}
    return tool


def normalize_webhook_url(raw: str) -> str:
    url = raw.strip()
    if not url:
        return ""
    url = url.rstrip("/")
    if not url.endswith("/webhook"):
        url = f"{url}/webhook"
    return url


def build_payload() -> dict:
    system = read_prompt("system.md")
    first_message = read_prompt("first-message.txt")
    webhook_url = normalize_webhook_url(os.getenv("WEBHOOK_PUBLIC_URL", ""))

    # LLM + voice run through Vapi billing — no separate OpenAI/ElevenLabs API keys needed.
    assistant: dict = {
        "name": "Venky - Venkat Personal Call Agent",
        "firstMessage": first_message,
        "model": {
            "provider": "openai",
            "model": os.getenv("VAPI_MODEL", "gpt-4o-mini"),
            "temperature": 0.7,
            "messages": [{"role": "system", "content": system}],
            "tools": [build_submit_message_tool(webhook_url)],
        },
        "voice": {
            "provider": "11labs",
            "voiceId": os.getenv("VAPI_VOICE_ID", "21m00Tcm4TlvDq8ikWAM"),
        },
        "endCallMessage": "Thank you. Goodbye.",
        "serverMessages": ["end-of-call-report", "tool-calls"],
    }

    if webhook_url:
        assistant["serverUrl"] = webhook_url

    return assistant


def main() -> None:
    api_key = os.getenv("VAPI_API_KEY", "").strip()
    if not api_key:
        print("Set VAPI_API_KEY in .env (from https://dashboard.vapi.ai)", file=sys.stderr)
        sys.exit(1)

    payload = build_payload()
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    with httpx.Client(base_url=VAPI_BASE, headers=headers, timeout=60) as client:
        if ASSISTANT_ID:
            r = client.patch(f"/assistant/{ASSISTANT_ID}", json=payload)
            action = "Updated"
        else:
            r = client.post("/assistant", json=payload)
            action = "Created"

    if r.status_code == 401:
        print(
            "API error 401 Unauthorized.\n"
            "Use your Vapi **Private** API key in .env (Dashboard → API Keys → Private Keys).\n"
            "The Public key only works for browser/web calls, not creating assistants.",
            file=sys.stderr,
        )
        sys.exit(1)

    if r.status_code >= 400:
        print(f"API error {r.status_code}:\n{r.text}", file=sys.stderr)
        sys.exit(1)

    data = r.json()
    aid = data.get("id", ASSISTANT_ID)
    print(f"{action} assistant: {aid}")
    print("\nAdd to your .env file:")
    print(f"ASSISTANT_ID={aid}")
    print(
        "\nNext: create a free Vapi phone number (no Twilio):\n"
        "  python scripts/setup_phone_number.py\n"
        "Or in Vapi Dashboard → Phone Numbers → Create → Free Vapi Number, "
        "then set Inbound assistant to this ID (leave Outbound empty)."
    )
    if not os.getenv("WEBHOOK_PUBLIC_URL", "").strip():
        print(
            "\nNote: WEBHOOK_PUBLIC_URL is not set yet — assistant created without message saving.\n"
            "After starting ngrok, set WEBHOOK_PUBLIC_URL=https://YOUR-NGROK.ngrok-free.app/webhook\n"
            "in .env and run this script again to enable saving messages."
        )


if __name__ == "__main__":
    main()
