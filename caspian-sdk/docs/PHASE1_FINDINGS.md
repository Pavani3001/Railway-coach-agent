# Phase 1 Findings: Caspian SDK Architecture Inspection

**Status**: ✅ Complete — Ready to proceed to Phase 2

---

## Executive Summary

The Caspian SDK in this repository is a **unified agent communication layer** designed for multi-channel integration. The core insight: **one handler works across all channels** (Telegram, Email, Slack, Discord, etc.) without branching logic.

**Key finding**: The Railway Maintenance application can be built **modularly on top of Caspian** without modifying SDK core files. Existing database models and sample agent code are already in place.

---

## 1. Multi-Channel Architecture

### How It Works

```
┌─────────────────────┐
│  Telegram Message   │
│  Email Message      │
│  Slack Message      │   ─→  [CommClient]  ─→  [@client.on_message]  ─→  Railway Agent Handler
│  Discord Message    │       (unified)            (single function)
└─────────────────────┘
```

### The Pattern

```python
from caspian_sdk import CommClient

client = CommClient()  # Reads CASPIAN_API_KEY and CASPIAN_BASE_URL from .env

# Connect channels
client.connect_email(username="railway-agent")
client.connect_telegram(bot_token=os.environ["TELEGRAM_BOT_TOKEN"])

# Single handler for ALL channels
@client.on_message
def handle(message):
    # message.channel tells you where it came from ("telegram", "email", etc.)
    # message.reply() sends back through the same channel
    # No branching needed
    return railway_agent_handler(message)

# Start listening
client.listen()
```

### Message Object Contract

All channels deliver a unified `Message` object:

```python
@dataclass
class Message:
    id: str                        # Unique message ID
    conversation_id: str           # Unified across channels (email thread = chat = DM)
    connection_id: str             # Which channel connection
    channel: str                   # "telegram", "email", "slack", etc.
    sender: dict | None            # Platform-specific sender metadata
    subject: str | None            # Email-only
    text: str | None               # Message body
    html: str | None               # HTML version
    media: list[dict]              # Attachments
    
    # Methods
    reply(text, html, blocks, media) → dict    # Send back through same channel
    react(emoji) → dict                        # Add reaction (Discord/Telegram)
    typing() → None                            # Show "typing..." indicator
```

---

## 2. Supported Channels & Integration Methods

### Directly in This Repository

| Channel | Implementation | Status |
|---------|---|---|
| **Telegram** | `server/src/comm_gateway/providers/telegram.py` | ✅ Production-ready |
| **Email (SES)** | `server/src/comm_gateway/providers/ses.py` | ✅ Production-ready |
| **Slack** | `server/src/comm_gateway/providers/slack.py` | ✅ In repo |
| **Discord** | `server/src/comm_gateway/providers/discord.py` | ✅ In repo |
| **GitHub** | `server/src/comm_gateway/providers/github.py` | ✅ In repo |
| **Bluesky** | `server/src/comm_gateway/providers/bluesky.py` | ✅ In repo |
| **WhatsApp** | `server/src/comm_gateway/providers/meta_whatsapp.py` | ✅ In repo |
| **Instagram DM** | `server/src/comm_gateway/providers/meta_messaging.py` | ✅ In repo |

### For Railway Maintenance Agent: Telegram + Email

Both Telegram and Email integrations are **production-ready** and do not require SDK modifications.

---

## 3. Provider Architecture (Channel Adapters)

Each provider implements a small interface:

```python
class ProviderBase:
    async def provision(request: ProvisionRequest) -> ProvisionResult:
        """Set up the channel (e.g., register Telegram webhook)"""
        
    async def send(message: OutboundMessage) -> SendResult:
        """Send a new message"""
        
    async def reply(message: OutboundMessage) -> SendResult:
        """Reply to an existing message (threading)"""
        
    def parse_webhook(body: bytes, headers: dict) -> list[InboundMessage]:
        """Convert platform webhook → Caspian message"""
        
    def verify_webhook(body: bytes, headers: dict, secret: str) -> bool:
        """Verify signature (HMAC, X.509, etc.)"""
```

**For Telegram**:
- `parse_webhook()` handles Telegram's JSON updates
- `verify_webhook()` validates `X-Telegram-Bot-API-Secret-Token` header
- `typing()` sends "typing" indicator automatically
- Reactions (tapbacks) work natively

**For Email**:
- `parse_webhook()` handles SNS + S3 raw MIME
- `verify_webhook()` validates AWS SNS signature
- Threading via RFC 5322 `Message-ID` / `References` headers
- Blocks degrade to clean HTML

**Key**: Providers handle all platform quirks. Your agent never sees them.

---

## 4. Deployment Modes

### Polling (`client.listen()`)

Suitable for **long-running processes** (CLI, container, dev host).

```python
client.listen(
    poll_interval=1.0,      # Poll every 1 second
    max_backoff=30.0,       # Max retry backoff
    ack="On it...",         # Send instant ack before handler runs
    concurrency="queue"     # queue | debounce | drop | parallel
)
```

- Resilient to network failures (exponential backoff)
- Preserves message order per conversation
- No external webhook required
- **Used in `agent/railway_agent.py`**

### Webhook (`client.handle_webhook()`)

Suitable for **serverless deployments** (AWS Lambda, Vercel, Cloudflare Workers).

```python
@app.post("/webhook")
async def webhook_handler(request: Request):
    body = await request.body()
    headers = dict(request.headers)
    events = client.handle_webhook(
        body=body,
        headers=headers,
        secret=os.environ["CASPIAN_WEBHOOK_SECRET"]
    )
    # Dispatch events asynchronously if needed
    return {"ok": True}
```

The gateway POSTs events to your webhook URL; you verify signature and dispatch.

---

## 5. Existing Codebase Status

### ✅ Already in Place

| File | Status | Notes |
|------|--------|-------|
| `sdks/python/src/caspian_sdk/client.py` | ✅ Complete | Main SDK, 1300+ lines, production |
| `server/src/comm_gateway/providers/telegram.py` | ✅ Complete | Full Telegram integration |
| `server/src/comm_gateway/providers/ses.py` | ✅ Complete | Full Email integration |
| `database/models.py` | ✅ Complete | Coach, Prediction, Cluster, Alert, MaintenanceRequest |
| `database/database.py` | ✅ Complete | SQLAlchemy session factory |
| `database/init_db.py` | ✅ Complete | Schema initialization |
| `agent/railway_agent.py` | ⚠️ Partial | Basic structure, needs handler logic |
| `examples/one_handler_three_channels.py` | ✅ Complete | Gold-standard multi-channel example (90 lines) |
| `docs/CASPIAN_INTEGRATION.md` | ✅ Complete | Integration guide |

### ⚠️ In Progress / Incomplete

| Component | Status | What's Needed |
|-----------|--------|---------------|
| **ML Pipeline** | ❌ Not started | Regression, clustering, risk scoring |
| **FastAPI Backend** | ❌ Not started | Endpoints for coaches, predictions, analytics |
| **Railway AI Agent Handler** | ⚠️ Partial | Tool functions, prompt logic |
| **Alert Service** | ⚠️ Partial | Proactive alert delivery |
| **Web Dashboard** | ❌ Not started | React frontend |
| **Tests** | ❌ Not started | Unit, integration, end-to-end |

---

## 6. How to Connect Railway Agent to Caspian

### Pattern (From `examples/one_handler_three_channels.py`)

```python
# 1. Create client
client = CommClient()

# 2. Connect channels (Telegram + Email for Railway)
client.connect_email(username="railway-maintenance")
client.connect_telegram(bot_token=os.environ["TELEGRAM_BOT_TOKEN"])

# 3. Register handler
@client.on_message
def railway_handler(message: Message) -> None:
    """Single handler for Telegram + Email."""
    try:
        # Parse user intent
        intent = parse_intent(message.text)
        
        # Fetch data from backend API
        result = call_railway_tool(intent)
        
        # Reply through same channel
        message.reply(result)
    except Exception as e:
        message.reply(f"Error: {e}")

# 4. Start listening
client.listen()
```

### Environment Variables Required

```bash
# .env file
CASPIAN_API_KEY=comm_xxx_your_key_xxx
CASPIAN_BASE_URL=https://api.trycaspianai.com  # Or self-hosted

TELEGRAM_BOT_TOKEN=123456:ABCDEF...
EMAIL_USERNAME=railway-maintenance

# Backend
API_URL=http://127.0.0.1:8001
APP_API_KEY=dev-secret-key
```

### No SDK Modification Required

- Do NOT edit `sdks/python/` or `server/src/comm_gateway/`
- Your railway agent lives in `agent/railway_agent.py` (or better, a dedicated `railway-maintenance/` folder)
- Import `CommClient` and call its public API

---

## 7. Critical Insights for Phase 2+

### 1. One Handler, Many Channels
There is **no** separate Telegram handler and Email handler. One function serves both.

```python
@client.on_message
def handle(message):
    # Same code runs whether message came from Telegram or Email
    # Use message.channel to customize if needed
    if message.channel == "telegram":
        # Optional: Telegram-specific formatting
        pass
    message.reply(...)
```

### 2. Threading is Unified
- Email threads map to `conversation_id`
- Telegram chats map to `conversation_id`
- Slack threads map to `conversation_id`
- Your agent talks to ONE `conversation_id`, not multiple threads

### 3. Blocks Degrade Gracefully
```python
from caspian_sdk import blocks as b

message.reply(blocks=[
    b.card(title="Coach MC-104", buttons=[{"label": "View", "url": "..."}]),
])
# On Slack: Block Kit rendering
# On Discord: Embed + buttons
# On Telegram: Inline keyboard
# On Email: Clean HTML
# On SMS: Plain text summary
```

### 4. Proactive Alerts
```python
# From alert_service.py or anywhere
client.send_message(
    conversation_id="...",
    text="Coach MC-104 is now HIGH RISK"
)
# Or initiate a new conversation
client.initiate(
    connection_id="...",
    recipient="user-identifier",
    text="Alert!"
)
```

### 5. Message Ordering & Concurrency
```python
client.listen(concurrency="queue")  # Preserves order per conversation
client.listen(concurrency="parallel")  # Fast but may reorder
```

---

## 8. Files to NOT Modify

These are SDK core and provider implementations. Modifications will cause merge conflicts and maintenance headaches.

```
❌ sdks/python/src/caspian_sdk/
❌ sdks/typescript/src/
❌ server/src/comm_gateway/providers/
❌ server/src/comm_gateway/config.py
```

## Files That ARE Safe to Modify/Extend

```
✅ agent/railway_agent.py (already exists, add your logic)
✅ api/
✅ database/
✅ ml/
✅ services/
✅ dashboard/
✅ tests/
✅ .env (create from .env.example)
```

---

## 9. Gold Standard Example

See [`examples/one_handler_three_channels.py`](../examples/one_handler_three_channels.py) (90 lines).

This is the exact pattern the Railway agent should follow:

1. Instantiate `CommClient()`
2. Connect channels: `client.connect_email(...)` and `client.connect_telegram(...)`
3. Register one `@client.on_message` handler
4. Call `client.listen()`

---

## 10. What Caspian Does NOT Do

- **Does NOT** decide what the agent says (that's your LLM/logic)
- **Does NOT** replace FastAPI backend (API still needed for coach data)
- **Does NOT** include ML models (you build regression/clustering)
- **Does NOT** include dashboard (you build the frontend)

**What Caspian DOES**:
- Routes messages from all channels to one handler
- Verifies webhook signatures
- Manages threading & conversation continuity
- Degrades blocks across channels
- Retries on failure
- Handles reconnection & backoff

---

## 11. Recommended Next Steps (Phase 2+)

### Phase 2: Railway Dataset & Database
- Generate realistic coach data → `data/coaches.csv`
- Run `database/init_db.py` to create schema

### Phase 3: ML Pipeline
- `ml/data_preprocessing.py` — prepare data
- `ml/regression_model.py` — predict maintenance timing
- `ml/clustering_model.py` — group coaches
- `ml/risk_engine.py` — score risk level
- `ml/train.py` — train models, save with joblib

### Phase 4: FastAPI Backend
- `api/routes/coaches.py` — GET /coaches, GET /coaches/{id}, etc.
- `api/routes/predictions.py` — GET /coaches/{id}/prediction
- `api/routes/analytics.py` — GET /analytics/clusters, etc.

### Phase 5: Railway AI Agent Handler
- Enhance `agent/railway_agent.py` with real tools
- Create `agent/tools.py` for helper functions
- Implement NLP intent parsing

### Phase 6: Caspian Integration
- Wire agent handler into `@client.on_message`
- Test Telegram + Email with real messages

### Phase 7+: Alerts, Dashboard, Tests

---

## Summary

✅ **Caspian SDK is production-ready and well-architected.**
✅ **Multi-channel support is built-in and trivial to use.**
✅ **Telegram and Email providers are complete.**
✅ **Database models are already defined.**
✅ **One handler pattern is the correct approach.**
✅ **No SDK modifications are needed.**

**Status**: Ready to proceed to Phase 2: Railway Dataset & Database.

---

**Last Updated**: 2026-08-15  
**Document**: Phase 1 Inspection Summary  
**Next**: Phase 2 — Railway Dataset & ML Pipeline
