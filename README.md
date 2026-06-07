# Venkat's personal call agent (Venky)

**Venky** handles **incoming calls only** — when someone dials your number and you are busy, Venky answers, introduces itself as Venkat's Personal AI Agent, converses politely, takes messages, and delivers them to you.

**Vapi-only setup:** You need a single [Vapi](https://vapi.ai) account. No Twilio, OpenAI, or ElevenLabs accounts are required — voice, LLM, and phone numbers are billed through Vapi.

## What callers hear

1. **Opening (always):** "Hi. I am Venky, Venkat's Personal AI Agent. He is currently busy. Please talk to me if you are fine."
2. Venky listens and chats politely; collects name, callback number, and message when appropriate.
3. Reads the message back, saves it via `submit_message`, then ends warmly.

## Prerequisites

- [Vapi](https://dashboard.vapi.ai) account + `VAPI_API_KEY`
- A **free Vapi phone number** (US, up to 10 per account) — no Twilio
- [ngrok](https://ngrok.com) (or similar) to expose your local webhook during dev

## Quick start (Vapi only)

### 1. Install

```bash
cd venkat-call-agent
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env   # then edit .env — set VAPI_API_KEY only
```

### 2. Create Venky in Vapi

```bash
python scripts/create_assistant.py
```

Copy `ASSISTANT_ID` into `.env`.

### 3. Start webhook + ngrok

Terminal 1:

```bash
python webhook/server.py
```

Terminal 2:

```bash
ngrok http 8787
```

Add to `.env`:

```env
WEBHOOK_PUBLIC_URL=https://YOUR-NGROK.ngrok-free.app/webhook
```

Re-run both scripts so Vapi gets the webhook URL:

```bash
python scripts/create_assistant.py
python scripts/setup_phone_number.py
```

### 4. Get a free phone number (no Twilio)

**Option A — script (recommended):**

```bash
python scripts/setup_phone_number.py
```

Creates a Vapi-provided US number linked to Venky. Optional: set `VAPI_AREA_CODE=415` in `.env` first.

**Option B — dashboard:**

[Vapi Dashboard → Phone Numbers](https://dashboard.vapi.ai) → **Create** → **Free Vapi Number** → set **Inbound assistant** to your `ASSISTANT_ID`. Leave **Outbound** empty.

Wait 1–2 minutes for the number to activate.

### 5. Test

Call your Vapi number. Check `data/messages/` for saved messages.

## What you pay

| Service | Needed? |
|---------|---------|
| **Vapi** | Yes — voice minutes + platform usage |
| **Twilio** | No — use free Vapi numbers instead |
| **OpenAI / ElevenLabs** | No separate keys — Vapi routes and bills these |
| **ngrok** | Free tier fine for dev |
| **Email / Notion** | Optional extras |

See [vapi.ai/pricing](https://vapi.ai/pricing). Free Vapi numbers have daily call limits; fine for personal use.

## Optional: email / Notion

Messages are always saved locally in `data/messages/`. Email and Notion are optional — see `.env.example`.

## Compliance

- Venky identifies as Venkat's AI agent (configured in prompts).
- Disclose recording if you enable Vapi recording.
- Personal use only; do not impersonate a human.

## Project layout

```
venkat-call-agent/
├── prompts/                  # Venky system prompt + first message
├── scripts/
│   ├── create_assistant.py   # Create/update Vapi assistant
│   └── setup_phone_number.py # Free Vapi number (no Twilio)
├── webhook/                  # Vapi webhooks → local store
└── data/messages/            # Local message store (gitignored)
```
