# Railway Agent Demo

This demo shows how to verify the Caspian AI agent working on both Telegram and Email.

## Required environment variables

- `CASPIAN_API_KEY`: Your Caspian API key from the Caspian dashboard.
- `APP_API_KEY`: Local API key used by the agent to query the FastAPI backend.
- `ALERT_CONNECTION_ID`: The Caspian connection id used for proactive alerts.
- `ALERT_RECIPIENT`: Recipient identifier for proactive alert initiation.
- `TELEGRAM_BOT_TOKEN`: Telegram bot token from @BotFather.
- `EMAIL_USERNAME`: Optional username for the connected email address; defaults to `railway-agent`.

## What the agent does

- Connects a Caspian email inbox via `client.connect_email(username=EMAIL_USERNAME)`.
- Connects Telegram via `client.connect_telegram(TELEGRAM_BOT_TOKEN)`.
- Uses a single `@client.on_message` handler for both channels.
- Replies through the same channel the message arrived on.
- Sends proactive alerts with `client.initiate(connection_id, recipient, text)`.

## Start the API server

```powershell
Set-Location -LiteralPath 'C:\Users\M PAVANI\Desktop\caspain\caspian-sdk'
.\.venv\Scripts\Activate.ps1
python -m uvicorn api.main:app --reload --port 8001
```

## Start the agent

```powershell
Set-Location -LiteralPath 'C:\Users\M PAVANI\Desktop\caspain\caspian-sdk'
.\.venv\Scripts\Activate.ps1
python -m agent.railway_agent
```

## Test Telegram flow

1. Send a message to your connected Telegram bot.
2. Message text: `status coach-001`.
3. The agent should reply through the same Telegram chat.

## Test Email flow

1. Send an email to the connected agent address shown at startup.
2. Subject or body can contain `status coach-001`.
3. The agent should reply by email to the sender.

## Notes

- If `CASPIAN_API_KEY` is missing, the agent exits with a clear error.
- If `TELEGRAM_BOT_TOKEN` is missing, the agent still starts and only email is active.
- `ALERT_CONNECTION_ID` and `ALERT_RECIPIENT` are required for sending proactive alerts.
