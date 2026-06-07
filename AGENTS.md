# Venky call agent — agent notes

- **Scope:** Incoming calls only. Venky answers when someone calls Venkat's number; no outbound dialing.
- **Billing:** Vapi-only. No Twilio/OpenAI/ElevenLabs accounts required; use free Vapi phone numbers via `scripts/setup_phone_number.py`.
- **Persona:** Venky, Venkat's Personal AI Agent. Opening line is in `prompts/first-message.txt`.
- **Voice stack:** Vapi assistant from `scripts/create_assistant.py`; prompts are source of truth.
- **After prompt changes:** `python scripts/create_assistant.py`
- **Webhook:** `python webhook/server.py` — `submit_message` tool + end-of-call reports.
- **MCP:** `venkat-call-agent` in `.cursor/mcp.json` for message inspection in Cursor.
- **Notion/email:** optional; messages always land in `data/messages/`.
