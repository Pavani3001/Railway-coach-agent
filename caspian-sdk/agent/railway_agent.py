from __future__ import annotations

import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv

# Ensure local SDK is importable
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDK_PATH = os.path.join(ROOT, "sdks", "python", "src")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if SDK_PATH not in sys.path:
    sys.path.insert(0, SDK_PATH)

# Load .env from the project root (parent of the agent/ directory),
# using ROOT which is resolved from __file__ — works regardless of cwd.
load_dotenv(Path(ROOT) / ".env", override=True)

from caspian_sdk.client import CommClient
from database.database import get_session
from database.models import Alert
from services.alert_service import send_unsent_alerts as _send_unsent_alerts


API_URL = os.environ.get("API_URL", "http://127.0.0.1:8001")
APP_API_KEY = os.environ.get("APP_API_KEY")
ALERT_CONNECTION_ID = os.environ.get("ALERT_CONNECTION_ID")
ALERT_RECIPIENT = os.environ.get("ALERT_RECIPIENT")
EMAIL_USERNAME = os.environ.get("EMAIL_USERNAME", "railway-agent")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CASPIAN_API_KEY = os.environ.get("CASPIAN_API_KEY")


def send_unsent_alerts(client: CommClient) -> None:
    """Wrapper around alert_service.send_unsent_alerts for agent startup."""
    if not ALERT_CONNECTION_ID or not ALERT_RECIPIENT:
        print("ALERT_CONNECTION_ID or ALERT_RECIPIENT not configured; skipping send")
        return
    session = get_session()
    try:
        sent = _send_unsent_alerts(client, session, ALERT_CONNECTION_ID, ALERT_RECIPIENT)
        if sent > 0:
            print(f"Sent {sent} alert(s) -> {ALERT_RECIPIENT}")
        else:
            print("No unsent alerts to deliver")
    except Exception:
        print(f"Failed to send unsent alerts: {traceback.format_exc()}")
    finally:
        session.close()


def fetch_coach_list() -> list[dict] | None:
    headers = {"X-API-KEY": APP_API_KEY} if APP_API_KEY else {}
    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(f"{API_URL}/coaches", headers=headers)
            if r.status_code == 200:
                return r.json()
    except Exception:
        print("fetch_coach_list failed", traceback.format_exc())
    return None


def query_coach(coach_id: str) -> Optional[dict]:
    headers = {"X-API-KEY": APP_API_KEY} if APP_API_KEY else {}
    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(f"{API_URL}/coaches/{coach_id}", headers=headers)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
            print(f"coach query returned status {r.status_code}")
    except Exception:
        print("coach query failed", traceback.format_exc())
    return None


def format_coach_summary(coach: dict) -> str:
    return (
        f"{coach.get('coach_id')} — type={coach.get('coach_type')} | "
        f"condition={coach.get('condition_score')} | risk={coach.get('risk') or 'unknown'}"
    )


def format_coach_detail(data: dict) -> str:
    pred = data.get("latest_prediction") or {}
    return (
        f"Coach {data.get('coach_id')}\n"
        f"Type: {data.get('coach_type')}\n"
        f"Condition score: {data.get('condition_score')}\n"
        f"Usage hours: {data.get('usage_hours')}\n"
        f"Mileage km: {data.get('mileage_km')}\n"
        f"Risk: {data.get('risk') or 'unknown'}\n"
        f"Predicted days to maintenance: {pred.get('predicted_days_to_maintenance') or 'n/a'}\n"
        f"Next recommended inspection: {next_inspection_text(data)}"
    )


def next_inspection_text(data: dict) -> str:
    pred = data.get("latest_prediction") or {}
    days = pred.get("predicted_days_to_maintenance")
    if days is None:
        return "unknown"
    if isinstance(days, (int, float)):
        return f"in about {int(round(days))} days"
    return "unknown"


def parse_user_query(text: str) -> dict:
    raw = (text or "").strip()
    normalized = raw.lower()
    if not raw:
        return {"intent": "unknown", "raw": raw}

    if re.search(r"\b(summary|overview|dashboard)\b", normalized):
        return {"intent": "summary", "raw": raw}

    if re.search(r"\b(due|due soon|due for maintenance|maintenance soon|needs maintenance)\b", normalized):
        return {"intent": "due_soon", "raw": raw}

    if re.search(r"\b(status|details|profile)\b", normalized):
        match = re.search(r"(?:status|details|profile)\s+([a-z0-9-]+)", raw, re.I)
        if match:
            return {"intent": "status", "coach_id": match.group(1), "raw": raw}
        if re.search(r"\b(all coaches|all coach)\b", normalized):
            return {"intent": "status_all", "raw": raw}
        return {"intent": "status", "raw": raw}

    if re.search(r"\b(risk|risk level|how risky)\b", normalized):
        match = re.search(r"(?:risk(?:\s+level)?(?:\s+of)?|how\s+risky\s+is)\s*([a-z0-9-]+)", raw, re.I)
        if not match:
            match = re.search(r"\b([a-z0-9-]+)\??$", raw, re.I)
        if match:
            return {"intent": "risk", "coach_id": match.group(1), "raw": raw}
        return {"intent": "risk", "raw": raw}

    if re.search(r"\b(maintenance|service|inspection)\b", normalized):
        match = re.search(r"(?:maintenance|service|inspection)(?:\s+for)?\s+([a-z0-9-]+)", raw, re.I)
        if match:
            return {"intent": "maintenance", "coach_id": match.group(1), "raw": raw}
        return {"intent": "maintenance", "raw": raw}

    if re.search(r"\b(next\s+inspection|inspection\s+schedule)\b", normalized):
        match = re.search(r"(?:next\s+inspection|inspection\s+schedule)\s+([a-z0-9-]+)", raw, re.I)
        if match:
            return {"intent": "next_inspection", "coach_id": match.group(1), "raw": raw}
        return {"intent": "next_inspection", "raw": raw}

    if re.search(r"\b(alert|notify)\b", normalized):
        match = re.search(r"(?:alert|notify)\s+([a-z0-9-]+)", raw, re.I)
        if match:
            return {"intent": "alert", "coach_id": match.group(1), "raw": raw}
        return {"intent": "alert", "raw": raw}

    if re.search(r"\b(help|commands|what can you do)\b", normalized):
        return {"intent": "help", "raw": raw}

    return {"intent": "unknown", "raw": raw}


def resolve_runtime_status(env: dict | None = None) -> dict:
    env = dict(os.environ) if env is None else dict(env)
    required = ["CASPIAN_API_KEY", "APP_API_KEY"]
    missing_required = [key for key in required if not env.get(key)]
    telegram_enabled = bool(env.get("TELEGRAM_BOT_TOKEN"))
    email_enabled = True
    return {
        "missing_required": missing_required,
        "telegram_enabled": telegram_enabled,
        "email_enabled": email_enabled,
    }


def command_help() -> str:
    return (
        "Railway Agent commands:\n"
        "• help\n"
        "• status <coach-id>\n"
        "• status all coaches\n"
        "• risk <coach-id>\n"
        "• maintenance <coach-id>\n"
        "• next inspection <coach-id>\n"
        "• alert <coach-id>\n"
        "• summary\n"
    )


def connect_all_channels(client: CommClient, env: dict | None = None) -> dict:
    env = env or os.environ
    status = resolve_runtime_status(env)
    connections = {}

    if env.get("EMAIL_USERNAME"):
        try:
            email_conn = client.connect_email(username=env["EMAIL_USERNAME"])
            connections["email"] = email_conn
            print(f"Email channel ready: {email_conn.get('address')}")
        except Exception as exc:
            print("connect_email failed:", exc)
            connections["email"] = None
    else:
        try:
            email_conn = client.connect_email(username="railway-agent")
            connections["email"] = email_conn
            print(f"Email channel ready: {email_conn.get('address')}")
        except Exception as exc:
            print("connect_email failed:", exc)
            connections["email"] = None

    telegram_token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if telegram_token:
        try:
            telegram_conn = client.connect_telegram(telegram_token)
            connections["telegram"] = telegram_conn
            print("Telegram channel ready, connection:", telegram_conn.get("id"))
        except Exception as exc:
            print("connect_telegram failed:", exc)
            connections["telegram"] = None
    else:
        print("TELEGRAM_BOT_TOKEN not configured or empty; Telegram channel disabled.")
        connections["telegram"] = None

    return connections


def main():
    print("Starting Railway agent...")

    runtime_status = resolve_runtime_status()
    missing = runtime_status["missing_required"]
    if missing:
        print("Missing required environment variables:", ", ".join(missing))
        print("Please add them to .env or your shell before running the agent.")
        raise SystemExit(1)

    client = CommClient()
    connect_all_channels(client, os.environ)


    @client.on_message
    def handle(message):
        try:
            text = (message.text or "").strip()
            if not text:
                message.reply("Sorry, I didn't get any text.")
                return

            parsed = parse_user_query(text)
            intent = parsed.get("intent")
            coach_id = parsed.get("coach_id")

            if intent == "help":
                message.reply(command_help())
                return

            if intent == "summary":
                coaches = fetch_coach_list()
                if not coaches:
                    message.reply("Unable to fetch the current railway summary.")
                    return
                high_risk = [c for c in coaches if (c.get("risk") or "").upper() in {"HIGH", "CRITICAL"}]
                lines = [format_coach_summary(c) for c in coaches[:5]]
                message.reply(
                    "Railway summary:\n"
                    + "\n".join(lines)
                    + f"\nHigh-risk coaches: {len(high_risk)}"
                )
                return

            if intent == "status_all":
                coaches = fetch_coach_list()
                if not coaches:
                    message.reply("Unable to fetch coach status list.")
                    return
                lines = [format_coach_summary(c) for c in coaches[:10]]
                message.reply("Top coaches:\n" + "\n".join(lines))
                return

            if intent in {"status", "maintenance", "risk", "next_inspection", "alert"}:
                if not coach_id:
                    message.reply("Please provide a coach ID, for example: status MC-001")
                    return
                data = query_coach(coach_id)
                if not data:
                    message.reply(f"No coach found for {coach_id}. Try 'help' for supported commands.")
                    return

                if intent == "status":
                    message.reply(format_coach_detail(data))
                    return

                if intent == "risk":
                    message.reply(f"Coach {coach_id} risk level: {data.get('risk') or 'unknown'}")
                    return

                if intent == "maintenance":
                    pred = data.get("latest_prediction") or {}
                    text_reply = (
                        f"Maintenance for {coach_id}:\n"
                        f"Predicted days to maintenance: {pred.get('predicted_days_to_maintenance') or 'unknown'}\n"
                        f"Condition: {data.get('condition_score')}\n"
                        f"Risk: {data.get('risk') or 'unknown'}\n"
                        f"Last maintenance: {data.get('last_maintenance_date') or 'unknown'}"
                    )
                    message.reply(text_reply)
                    return

                if intent == "next_inspection":
                    message.reply(f"Coach {coach_id} next inspection is {next_inspection_text(data)}")
                    return

                if intent == "alert":
                    if not ALERT_CONNECTION_ID or not ALERT_RECIPIENT:
                        message.reply("Alert configuration missing. Set ALERT_CONNECTION_ID and ALERT_RECIPIENT.")
                        return
                    alert_text = f"Proactive alert for {coach_id}: risk={data.get('risk') or 'unknown'}, condition={data.get('condition_score')}"
                    try:
                        client.initiate(ALERT_CONNECTION_ID, ALERT_RECIPIENT, alert_text)
                        message.reply(f"Proactive alert sent for {coach_id}.")
                    except Exception as exc:
                        message.reply("Failed to send proactive alert. Check ALERT_CONNECTION_ID and ALERT_RECIPIENT.")
                        print("proactive alert failed:", exc)
                    return

            if intent == "due_soon":
                try:
                    url = f"{API_URL}/maintenance/due-soon?days=30"
                    headers = {"X-API-KEY": APP_API_KEY} if APP_API_KEY else {}
                    with httpx.Client(timeout=10) as http_client:
                        r = http_client.get(url, headers=headers)
                    if r.status_code != 200:
                        message.reply("Unable to fetch due-soon maintenance list.")
                        return
                    items = r.json()
                    if not items:
                        message.reply("No coaches are due for maintenance within 30 days.")
                        return
                    lines = [f"{item['coach_id']}: {item['predicted_days']} days" for item in items[:5]]
                    message.reply("Due soon:\n" + "\n".join(lines))
                except Exception:
                    message.reply("Unable to fetch due-soon maintenance list.")
                return

            message.reply("Unknown command. Send 'help' for a list of supported railway commands.")
        except Exception:
            print("handler failed", traceback.format_exc())
            try:
                message.reply("An internal error occurred while processing your request. Please try again later.")
            except Exception:
                pass


    # deliver unsent alerts at startup
    try:
        send_unsent_alerts(client)
    except Exception:
        print("send_unsent_alerts failed", traceback.format_exc())

    # start listening (blocking)
    try:
        client.listen()
    except KeyboardInterrupt:
        print("Agent stopped by user")
    finally:
        client.close()


if __name__ == "__main__":
    main()
