# Caspian SDK Integration Notes

This file documents the key discoveries from inspecting the Caspian SDK in this repository and explains how the Railway Maintenance application should connect to Caspian without changing core SDK files.

## Summary

- The Caspian Python client exposes `CommClient` as the main integration point (see [sdks/python/src/caspian_sdk/client.py](sdks/python/src/caspian_sdk/client.py)).
- A single message handler is registered via the `@client.on_message` decorator and receives messages from all connected channels.
- The Python SDK supports connecting channels with `client.connect_telegram(...)` and `client.connect_email(...)` (examples in [examples/one_handler_three_channels.py](examples/one_handler_three_channels.py)).
- The gateway (server) implements channel adapters under `server/src/comm_gateway/providers/` (Telegram: `providers/telegram.py`, Email/SES: `providers/ses.py`).

## Relevant files

- `sdks/python/src/caspian_sdk/client.py` — `CommClient` implementation, `on_message` decorator, `connect_telegram`, `connect_email`, `listen()`, and `handle_webhook()`.
- `server/src/comm_gateway/providers/telegram.py` — official Telegram provider: webhook parsing, send/reply, typing, reactions.
- `server/src/comm_gateway/providers/ses.py` — SES / email provider: inbound SNS parsing, outbound RFC5322 MIME sends.
- `examples/one_handler_three_channels.py` — minimal example showing one `@client.on_message` handler used for Discord, Telegram, and Email.
- `examples/telegram_reminders.py`, `examples/email_triage.py` — additional usage examples.

## How to use one handler for multiple channels

1. Instantiate `CommClient` in your application (set `CASPIAN_API_KEY` via env or .env).
2. Connect channels your agent needs (e.g. `client.connect_telegram(bot_token=...)`, `client.connect_email(username=...)`).
3. Register a single handler with `@client.on_message` — the same function will be called for inbound messages from Telegram and Email (and others).
4. Start the client with `client.listen()` for a long-running process or use `client.handle_webhook(body, headers, secret)` for serverless/webhook deployments.

## Webhook vs polling (listen)

- `client.listen()` polls the gateway event stream and is suited for long-running processes (CLI, container, dev host).
- For serverless deployments (AWS Lambda, Vercel), use `CommClient.handle_webhook(...)` inside your HTTP handler; the gateway will POST events to the configured webhook.

## Environment / credentials

- Use environment variables or a `.env` file. `CommClient` resolves `CASPIAN_API_KEY` and `CASPIAN_BASE_URL` (legacy `COMM_*` names are supported).
- Telegram: provide `bot_token` to `connect_telegram` (or set via env and pass through your app config).
- Email: provision inbox via `connect_email(username=...)` — gateway may return the assigned inbox address.

## Best practices & recommendations for this project

- Keep the Railway application modular and separate from SDK code (place under a new folder such as `railway-maintenance-agent/`).
- Reuse `@client.on_message` to implement a single Railway AI Agent/handler that answers both Telegram and Email.
- Avoid modifying SDK core files. Integrate by calling `connect_telegram`/`connect_email` from your railway app and register handlers in your app code.
- For proactive alerts, use `client.send_message(...)` or `client.initiate(...)` to push into existing conversations; orchestration should live in the railway app `services/alert_service.py`.

## Short workflow example

1. Set `CASPIAN_API_KEY` and `TELEGRAM_BOT_TOKEN` in `.env`.
2. In your railway app: create `CommClient()`, call `connect_telegram(...)` and `connect_email(...)` if needed.
3. Register `@client.on_message` pointing at your Railway AI handler tools.
4. Run `client.listen()` (container) or wire `client.handle_webhook()` (serverless).

## Notes / caveats

- The SDK already provides many examples demonstrating multi-channel handlers — use them as references. Do not invent custom gateway protocols.
- The gateway's Telegram and SES providers implement platform-specific features (typing, reactions, callback buttons, SNS verification). Follow provider capabilities when designing features.

----
Generated during Phase 1 inspection — use this as the canonical integration reference for the railway application.
