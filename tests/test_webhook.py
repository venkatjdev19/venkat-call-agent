"""Integration tests for Venky webhook (no live Vapi call required)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    monkeypatch.chdir(ROOT)
    import webhook.server as srv

    monkeypatch.setattr(srv, "MESSAGES_DIR", tmp_path)
    return TestClient(srv.app)


def test_health(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_webhook_secret_rejected(client: TestClient, monkeypatch):
    import webhook.server as srv

    monkeypatch.setattr(srv, "WEBHOOK_SECRET", "test-secret")
    r = client.post("/webhook", json={"type": "ping"})
    assert r.status_code == 401


def test_submit_message_tool_call(client: TestClient, tmp_path):
    payload = {
        "message": {
            "type": "tool-calls",
            "call": {"id": "call-test-001"},
            "toolCallList": [
                {
                    "id": "tc-1",
                    "function": {
                        "name": "submit_message",
                        "arguments": json.dumps(
                            {
                                "caller_name": "Test Caller",
                                "callback_number": "+15551234567",
                                "message": "Please call back tomorrow.",
                                "urgent": False,
                            }
                        ),
                    },
                }
            ],
        }
    }
    r = client.post("/webhook", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert len(body["results"]) == 1
    assert "Message saved" in body["results"][0]["result"]

    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1
    saved = json.loads(files[0].read_text(encoding="utf-8"))
    assert saved["caller_name"] == "Test Caller"
    assert saved["call_id"] == "call-test-001"
    assert saved["source"] == "tool-call"


def test_end_of_call_report(client: TestClient, tmp_path):
    payload = {
        "message": {
            "type": "end-of-call-report",
            "call": {"id": "call-test-002"},
            "endedReason": "customer-ended-call",
            "transcript": "Venky: Hello.\nCaller: Goodbye.",
            "analysis": {"summary": "Brief test call"},
        }
    }
    r = client.post("/webhook", json=payload)
    assert r.status_code == 200
    assert r.json() == {"saved": True}
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_first_message_prompt():
    text = (ROOT / "prompts" / "first-message.txt").read_text(encoding="utf-8")
    assert "Venky" in text
    assert "Venkat's Personal AI Agent" in text
    assert "currently busy" in text


def test_system_prompt_inbound_only():
    text = (ROOT / "prompts" / "system.md").read_text(encoding="utf-8")
    assert "incoming" in text.lower()
    assert "outbound" in text.lower()


def test_assistant_payload_without_webhook(monkeypatch):
    monkeypatch.delenv("WEBHOOK_PUBLIC_URL", raising=False)
    from scripts.create_assistant import build_payload

    p = build_payload()
    assert p["firstMessage"]
    assert "Venky" in p["name"]
    assert p["model"]["tools"][0]["function"]["name"] == "submit_message"
    tool = p["model"]["tools"][0]
    assert "server" not in tool
    assert "serverUrl" not in p


def test_assistant_payload_with_webhook(monkeypatch):
    monkeypatch.setenv("WEBHOOK_PUBLIC_URL", "https://example.ngrok.app")
    from scripts.create_assistant import build_payload

    p = build_payload()
    assert p["serverUrl"] == "https://example.ngrok.app/webhook"
    assert p["model"]["tools"][0]["server"]["url"] == "https://example.ngrok.app/webhook/tool"


def test_vapi_phone_payload(monkeypatch):
    monkeypatch.setenv("ASSISTANT_ID", "asst-test-123")
    monkeypatch.setenv("VAPI_AREA_CODE", "415")
    monkeypatch.setenv("WEBHOOK_PUBLIC_URL", "https://example.ngrok.app/webhook")

    from scripts.setup_phone_number import build_phone_payload

    p = build_phone_payload()
    assert p["provider"] == "vapi"
    assert p["assistantId"] == "asst-test-123"
    assert p["numberDesiredAreaCode"] == "415"
    assert p["server"]["url"] == "https://example.ngrok.app/webhook"
