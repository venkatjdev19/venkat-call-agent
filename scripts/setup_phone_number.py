#!/usr/bin/env python3
"""Create a free Vapi phone number (no Twilio). Links it to Venky for inbound calls."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

VAPI_BASE = "https://api.vapi.ai"


def build_phone_payload() -> dict:
    assistant_id = os.getenv("ASSISTANT_ID", "").strip()
    if not assistant_id:
        print("Set ASSISTANT_ID in .env first (run scripts/create_assistant.py).", file=sys.stderr)
        sys.exit(1)

    payload: dict = {
        "provider": "vapi",
        "name": "Venky inbound line",
        "assistantId": assistant_id,
    }

    area = os.getenv("VAPI_AREA_CODE", "").strip()
    if area:
        payload["numberDesiredAreaCode"] = area

    webhook_url = os.getenv("WEBHOOK_PUBLIC_URL", "").strip()
    if webhook_url:
        url = webhook_url.rstrip("/")
        if not url.endswith("/webhook"):
            url = f"{url}/webhook"
        payload["server"] = {"url": url}

    return payload


def main() -> None:
    api_key = os.getenv("VAPI_API_KEY", "").strip()
    if not api_key:
        print("Set VAPI_API_KEY in .env (https://dashboard.vapi.ai)", file=sys.stderr)
        sys.exit(1)

    payload = build_phone_payload()
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    with httpx.Client(base_url=VAPI_BASE, headers=headers, timeout=60) as client:
        r = client.post("/phone-number", json=payload)

    if r.status_code == 401:
        print(
            "API error 401 Unauthorized.\n"
            "Use your Vapi **Private** API key in .env (Dashboard → API Keys → Private Keys).",
            file=sys.stderr,
        )
        sys.exit(1)

    if r.status_code >= 400:
        print(f"API error {r.status_code}:\n{r.text}", file=sys.stderr)
        sys.exit(1)

    data = r.json()
    phone_id = data.get("id", "?")
    number = data.get("number", data.get("phoneNumber", "?"))
    print(f"Created free Vapi number: {number}")
    print(f"PHONE_NUMBER_ID={phone_id}")
    print("\nAdd to .env:")
    print(f"PHONE_NUMBER_ID={phone_id}")
    print("\nWait 1–2 minutes for activation, then call the number to test Venky.")
    print("No Twilio account required — number is provided by Vapi (US only, up to 10 free).")


if __name__ == "__main__":
    main()
