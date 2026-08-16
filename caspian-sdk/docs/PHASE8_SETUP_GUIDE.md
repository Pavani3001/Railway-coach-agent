# Phase 8: Live Telegram & Email Testing — Setup & Validation Guide

**Date**: 2026-08-15  
**Status**: Ready for Live Channel Testing  
**Test Coverage**: 22/24 passing (2 require FastAPI backend running)

---

## Overview

Phase 8 validates the railway agent with **real Telegram and Email channels connected**. This phase bridges the gap between unit-tested logic (Phase 5-7) and production deployment by:

1. **Configuring live Telegram bot** with your own bot token
2. **Configuring live email account** for inbound/outbound messages
3. **Starting the agent** with real channel connections
4. **Testing end-to-end workflows** (user message → agent → response → alert)
5. **Verifying proactive alerts** reach operations teams

---

## Prerequisites

✅ Phases 1-7 completed and passing tests  
✅ FastAPI backend running (for live testing)  
✅ Coach data loaded in SQLite database  
✅ ML models trained and predictions available  

---

## Part 1: Telegram Bot Setup

### Step 1a: Create a Telegram Bot (if not already done)

1. Open Telegram and search for **@BotFather**
2. Send `/newbot`
3. Follow prompts:
   - Bot name: `Railway Maintenance Agent`
   - Bot username: `railway_maintenance_bot` (must be unique)
4. **Copy the token** (looks like: `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)
5. Save it in `.env`:

```env
TELEGRAM_BOT_TOKEN=<your-token-here>
```

### Step 1b: Enable Webhook (if using Caspian gateway)

If you're deploying on a server with public URL, register the webhook:

```bash
curl -X POST https://api.telegram.org/bot<TOKEN>/setWebhook \
  -d "url=https://<your-server>/internal/providers/telegram/webhooks"
```

For local development, you can use **Telegram polling** (enabled by default in Caspian).

### Step 1c: Test the Token

```bash
curl "https://api.telegram.org/bot<TOKEN>/getMe"
```

Should return:
```json
{
  "ok": true,
  "result": {
    "id": 123456789,
    "is_bot": true,
    "first_name": "Railway Maintenance Agent"
  }
}
```

---

## Part 2: Email Configuration

### Step 2a: Configure Email Account (Gmail Example)

If using Gmail with Caspian:

1. Enable **2-factor authentication** on your Gmail account
2. Generate **App Password** (not regular password):
   - Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
   - Select "Mail" and "Windows Computer"
   - Copy the 16-character password
3. Update `.env`:

```env
EMAIL_USERNAME=railway-agent
COMM_PROVIDERS=telegram,ses  # or your email provider
```

For **AWS SES** (recommended for production):

```env
COMM_PROVIDERS=ses,telegram
COMM_SES_REGION=us-east-1
COMM_SES_DOMAIN=your-domain.com
COMM_SES_S3_BUCKET=your-inbound-mail-bucket
COMM_SES_TOPIC_ARN=arn:aws:sns:us-east-1:123456789:mail-inbound
```

### Step 2b: Test Email Connection

```bash
# This will generate a unique inbound address
cd caspian-sdk
python -c "from caspian_sdk import CommClient; c = CommClient(); inbox = c.connect_email(username='railway-agent'); print(inbox['address'])"
```

Should output something like:
```
railway-agent-abc123@your-inbox-service.com
```

---

## Part 3: Alert Configuration

### Step 3a: Set Alert Destination

For **Telegram alerts**, create a test channel or group:

```bash
# Get your Telegram user ID
# Send a message to the bot, then check logs for chat_id

curl "https://api.telegram.org/bot<TOKEN>/getUpdates"
```

Find your `from.id` in the response. Then set:

```env
ALERT_CONNECTION_ID=conn_telegram_001
ALERT_RECIPIENT=<your-user-id>
```

For **Email alerts**:

```env
ALERT_CONNECTION_ID=conn_email_001
ALERT_RECIPIENT=your-email@example.com
```

### Step 3b: Verify Configuration

All environment variables must be set:

```env
CASPIAN_API_KEY=comm_...
APP_API_KEY=my-local-secret
TELEGRAM_BOT_TOKEN=...
EMAIL_USERNAME=railway-agent
ALERT_CONNECTION_ID=conn_001
ALERT_RECIPIENT=your-recipient
DATABASE_URL=sqlite:///railway.db
API_URL=http://127.0.0.1:8001
```

---

## Part 4: Start the Agent

### Step 4a: Start FastAPI Backend (Terminal 1)

```bash
cd api
python main.py
# Output: Uvicorn running on http://127.0.0.1:8001
```

### Step 4b: Start the Railway Agent (Terminal 2)

```bash
cd agent
python railway_agent.py
# Output: 
# "Connecting to Telegram..."
# "Connecting to email (railway-agent@...)"
# "Sending unsent alerts..."
# "Listening for messages..."
```

---

## Part 5: Live Channel Testing

### Test 5a: Send Telegram Message

1. Open Telegram
2. Find your bot (search: `@railway_maintenance_bot` or click the link from @BotFather)
3. Send a message:
   ```
   status MC-001
   ```
4. Expected response:
   ```
   Coach MC-001
   Type: [coach type]
   Condition score: [score]
   Usage hours: [hours]
   Mileage km: [km]
   Risk: [risk level]
   ...
   ```

### Test 5b: Send Email Message

1. Send an email to the inbound address (from Step 2b output)
2. Subject and body don't matter; the agent reads the full text
3. Try:
   ```
   Subject: Check my coaches
   Body: maintenance MC-005
   ```
4. Expected: Agent sends reply to your email address

### Test 5c: Test Status Queries

Try these commands (on Telegram or email):

```
status MC-001          # Full coach details
risk MC-010            # Risk level only
maintenance MC-015     # Maintenance prediction
summary                # Top coaches + risk count
status-all             # All coaches
help                   # Supported commands
```

### Test 5d: Verify Alerts

Alerts should have been sent when the agent started (if any unsent alerts exist in DB).

To trigger a test alert manually:

```
alert MC-042           # Send alert for a high-risk coach
```

Check your alert recipient (Telegram user or email) for incoming alert messages.

---

## Part 6: Run Integration Tests

### Full Test Suite

```bash
pytest tests/test_phase8_live_channels.py -v
```

### Expected Results

```
✅ 22 passed (config checks, parsing, formatting, alert logic)
⏭️ 2 skipped (require FastAPI backend running)
```

### Key Tests

| Test | Purpose | Pass Condition |
|------|---------|---|
| `test_telegram_connection_config` | Token is set | Token contains `:` |
| `test_email_connection_config` | Email user is set | Non-empty string |
| `test_alert_connection_config` | Alert routing configured | Both `ALERT_CONNECTION_ID` and `ALERT_RECIPIENT` set |
| `test_agent_parses_status_command_from_telegram` | Parsing works | Intent=`status`, coach_id=`MC-001` |
| `test_coach_list_query_returns_data` | Backend accessible | Returns list of coaches (skip if backend offline) |
| `test_workflow_telegram_to_alert_delivery` | Full flow works | E2E message → parse → query → format → send |

---

## Part 7: Troubleshooting

### Issue: "No connection could be made" (Port 8001)

**Cause**: FastAPI backend not running

**Fix**:
```bash
cd api
python main.py
```

### Issue: "Telegram token invalid" or "401 Unauthorized"

**Cause**: Token not copied correctly or expired

**Fix**:
- Verify token in `.env` (should be `DIGITS:ABC-xyz...`)
- Double-check token from @BotFather (copy exactly)
- Request new token from @BotFather if unsure

### Issue: "ALERT_CONNECTION_ID not configured"

**Cause**: Alert environment variables missing

**Fix**:
```env
ALERT_CONNECTION_ID=conn_001
ALERT_RECIPIENT=your-telegram-user-id-or-email
```

Restart the agent after updating `.env`.

### Issue: "No coaches found in database"

**Cause**: Database not initialized or Phase 2 not completed

**Fix**:
```bash
python database/init_db.py
python data/generate_coaches.py  # If needed
```

### Issue: Agent starts but won't respond to messages

**Cause**: Handler registration failed or message not reaching agent

**Fix**:
1. Check agent console for errors
2. Verify Telegram bot token: `curl https://api.telegram.org/bot<TOKEN>/getMe`
3. Restart agent: `Ctrl+C` then `python railway_agent.py`
4. Send message again and check logs

---

## Part 8: Deployment Checklist

Before moving to Phase 9 (Dashboard), verify:

- ✅ Telegram bot responds to messages
- ✅ Email inbound messages are received and answered
- ✅ Agent parses all command types correctly
- ✅ Coach data queries return expected results
- ✅ Alerts are delivered to configured recipient
- ✅ All Phase 8 tests passing
- ✅ No errors in agent logs over 30+ message exchange

---

## Example Workflow

### Scenario: Operations team monitors high-risk coach

1. **Alert Generation** (Phase 3 ML)
   - Prediction service runs and creates alert for MC-042 (CRITICAL risk)
   - Alert stored in DB with `sent=False`

2. **Agent Startup** (Phase 7)
   - Agent loads all unsent alerts
   - Sends alert to operations team via `client.initiate()`
   - Telegram: `ALERT [CRITICAL] coach MC-042: ...`
   - Email: Same message to operations inbox

3. **Operations Response** (Phase 8)
   - Team replies on Telegram: `status MC-042`
   - Agent parses query and calls `/coaches/MC-042` endpoint
   - Agent responds with full details: condition, risk, predicted maintenance days
   - Team decides action (schedule maintenance, inspect, etc.)

4. **Follow-up**
   - Team sends: `maintenance MC-042`
   - Agent provides detailed prediction: `Predicted days to maintenance: 2.5 days`
   - Team schedules immediate maintenance

---

## Next Steps

### Phase 9: Dashboard
- Build web frontend at `apps/dashboard/`
- Real-time coach status display
- Alert timeline view
- Manual alert trigger UI
- Mobile-responsive design

### Deployment
- Document cloud hosting options
- Set up monitoring and logging
- Configure auto-scaling
- Plan maintenance procedures

---

## Files Modified/Created

```
✅ NEW: tests/test_phase8_live_channels.py (24 tests, 22 passing)
```

**No changes to agent or backend code — Phase 8 is pure testing and setup documentation.**

---

**Status**: Ready for Phase 9: Dashboard Development  
**Handoff**: See [Phase 7 Report](PHASE7_COMPLETION.md) for prior context.
