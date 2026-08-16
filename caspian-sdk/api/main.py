from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List

from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from database.database import get_session
from database.models import Coach, Prediction, ClusterAssignment, Alert, MaintenanceRequest
from ml.risk_engine import risk_from
from api.schemas import (
    CoachSummary,
    CoachDetail,
    MaintenanceRequestIn,
    AnalyticsSummary,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("railway.api")

ROOT = Path(__file__).resolve().parent.parent
SDK_PATH = ROOT / "sdks" / "python" / "src"
if str(SDK_PATH) not in sys.path:
    sys.path.insert(0, str(SDK_PATH))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env", override=True)

API_KEY = os.environ.get("APP_API_KEY")


# ===========================================================================
# Caspian notification helper
# ===========================================================================
def send_caspian_notification(coach_id: str, requested_by: str, notes: str) -> dict:
    """Send a Caspian notification about the maintenance request.

    Uses the correct SDK mechanism per channel:
    - Telegram: send_message() into an existing conversation (Telegram bots
      cannot cold-start (initiate) a DM — a user must message the bot first).
    - Email: initiate() to a valid recipient address.

    Returns a dict with 'status' (True/False) and channel-level details.
    Never raises — failures are logged and returned as a dict.
    """
    logger.info("Notification triggered: maintenance request for coach %s by %s", coach_id, requested_by)

    caspian_key = os.environ.get("CASPIAN_API_KEY")
    if not caspian_key:
        logger.error("Notification not attempted: CASPIAN_API_KEY not configured (set in .env)")
        return {"status": False, "error": "CASPIAN_API_KEY not configured", "channels": {}}

    try:
        from caspian_sdk import CommClient  # noqa: E402
        client = CommClient()
    except Exception as exc:
        logger.error("Notification failed: Caspian CommClient init error: %s", exc)
        return {"status": False, "error": f"CommClient init failed: {exc}", "channels": {}}

    text = (
        f"Maintenance request\n"
        f"Coach: {coach_id}\n"
        f"Requested by: {requested_by}\n"
        f"Notes: {notes or ''}\n"
    )

    result: dict = {"status": False, "channels": {}}
    any_sent = False

    # ------------------------------------------------------------------
    # 1. TELEGRAM — send_message() into an existing conversation
    #    (Telegram bots cannot cold-start; requires an existing conversation)
    # ------------------------------------------------------------------
    telegram_conn_id = os.environ.get("TELEGRAM_CONNECTION_ID")
    telegram_fallback_conn = os.environ.get("ALERT_CONNECTION_ID")
    try:
        tg_conversations = client.list_conversations(telegram_conn_id or telegram_fallback_conn) \
            if (telegram_conn_id or telegram_fallback_conn) else []
    except Exception as exc:
        logger.warning("Could not list Telegram conversations: %s", exc)
        tg_conversations = []

    tg_sent = False
    if tg_conversations:
        # Use the most recently active conversation
        tg_conv_id = tg_conversations[0].get("id")
        logger.info("Notification triggered: Telegram channel selected, conversation=%s", tg_conv_id)
        try:
            resp = client.send_message(tg_conv_id, text)
            logger.info("Telegram notification sent successfully: %s", resp)
            result["channels"]["telegram"] = {"status": True, "conversation": tg_conv_id}
            any_sent = True
            tg_sent = True
        except Exception as exc:
            logger.error("Telegram notification failed: %s", exc)
            result["channels"]["telegram"] = {"status": False, "error": str(exc)}
    else:
        logger.warning("Notification not sent to Telegram: no existing conversation found. "
                       "A user must message the bot first so a conversation exists.")
        result["channels"]["telegram"] = {"status": False, "error": "no existing Telegram conversation (user must message the bot first)"}

    # ------------------------------------------------------------------
    # 2. EMAIL — initiate() to a valid recipient address
    # ------------------------------------------------------------------
    email_conn_id = os.environ.get("ALERT_CONNECTION_ID")
    recipient = os.environ.get("ALERT_RECIPIENT")

    if email_conn_id and recipient and "@" in recipient:
        logger.info("Notification triggered: Email channel selected, connection=%s recipient=%s", email_conn_id, recipient)
        try:
            resp = client.initiate(email_conn_id, recipient, text)
            logger.info("Email notification sent successfully: %s", resp)
            result["channels"]["email"] = {"status": True}
            any_sent = True
        except Exception as exc:
            logger.error("Email notification failed: %s", exc)
            result["channels"]["email"] = {"status": False, "error": str(exc)}
    else:
        reason = "ALERT_RECIPIENT not a valid email address" if email_conn_id and recipient else "email connection or recipient not configured"
        logger.warning("Email notification not sent: %s", reason)
        result["channels"]["email"] = {"status": False, "error": reason}

    result["status"] = any_sent

    try:
        client.close()
    except Exception:
        pass

    return result


def get_db():
    db = get_session()
    try:
        yield db
    finally:
        db.close()


def require_api_key(x_api_key: str | None = Header(None)):
    if API_KEY:
        if not x_api_key or x_api_key != API_KEY:
            raise HTTPException(status_code=401, detail="Invalid or missing API key")


def optional_api_key(x_api_key: str | None = Header(None)):
    """Optional API key check — for public dashboard endpoints."""
    if API_KEY and x_api_key and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


app = FastAPI(title="Railway Maintenance API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/dashboard", StaticFiles(directory="apps/dashboard", html=True), name="dashboard")



@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/coaches", response_model=List[CoachSummary])
def list_coaches(db: Session = Depends(get_db), _=Depends(require_api_key)):
    coaches = db.query(Coach).all()
    summaries: List[CoachSummary] = []
    for c in coaches:
        pred = (
            db.query(Prediction)
            .filter(Prediction.coach_id == c.coach_id)
            .order_by(Prediction.created_at.desc())
            .first()
        )
        cluster = (
            db.query(ClusterAssignment)
            .filter(ClusterAssignment.coach_id == c.coach_id)
            .order_by(ClusterAssignment.created_at.desc())
            .first()
        )
        risk = None
        if pred:
            risk = risk_from(pred.predicted_days_to_maintenance, c.condition_score or 0, c.usage_hours or 0, c.repair_count or 0, c.inspection_score or 0)
        summaries.append(
            CoachSummary(
                coach_id=c.coach_id,
                coach_type=c.coach_type,
                condition_score=c.condition_score,
                operational_status=c.operational_status,
                cluster_id=cluster.cluster_id if cluster else None,
                predicted_days_to_maintenance=pred.predicted_days_to_maintenance if pred else None,
                risk=risk,
            )
        )
    return summaries


@app.get("/coaches/{coach_id}", response_model=CoachDetail)
def coach_detail(coach_id: str, db: Session = Depends(get_db), _=Depends(require_api_key)):
    c = db.query(Coach).filter(Coach.coach_id == coach_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="coach not found")
    pred = (
        db.query(Prediction).filter(Prediction.coach_id == coach_id).order_by(Prediction.created_at.desc()).first()
    )
    cluster = (
        db.query(ClusterAssignment).filter(ClusterAssignment.coach_id == coach_id).order_by(ClusterAssignment.created_at.desc()).first()
    )
    risk = None
    if pred:
        risk = risk_from(pred.predicted_days_to_maintenance, c.condition_score or 0, c.usage_hours or 0, c.repair_count or 0, c.inspection_score or 0)
    return CoachDetail(
        coach_id=c.coach_id,
        coach_type=c.coach_type,
        age_years=c.age_years,
        mileage_km=c.mileage_km,
        usage_hours=c.usage_hours,
        trips_completed=c.trips_completed,
        last_maintenance_date=c.last_maintenance_date,
        maintenance_count=c.maintenance_count,
        repair_count=c.repair_count,
        component_failure_count=c.component_failure_count,
        condition_score=c.condition_score,
        brake_condition=c.brake_condition,
        engine_condition=c.engine_condition,
        electrical_condition=c.electrical_condition,
        wheel_condition=c.wheel_condition,
        inspection_score=c.inspection_score,
        current_location=c.current_location,
        operational_status=c.operational_status,
        latest_prediction={
            "predicted_days_to_maintenance": pred.predicted_days_to_maintenance,
            "confidence": pred.confidence,
            "created_at": pred.created_at,
        }
        if pred
        else None,
        latest_cluster={"cluster_id": cluster.cluster_id, "label": cluster.cluster_label, "created_at": cluster.created_at} if cluster else None,
        risk=risk,
    )


@app.get("/coaches/{coach_id}/prediction")
def coach_prediction(coach_id: str, db: Session = Depends(get_db), _=Depends(require_api_key)):
    pred = db.query(Prediction).filter(Prediction.coach_id == coach_id).order_by(Prediction.created_at.desc()).first()
    if not pred:
        raise HTTPException(status_code=404, detail="prediction not found")
    return {
        "coach_id": pred.coach_id,
        "predicted_days_to_maintenance": pred.predicted_days_to_maintenance,
        "predicted_urgency": pred.predicted_urgency,
        "confidence": pred.confidence,
        "created_at": pred.created_at,
    }


@app.get("/coaches/{coach_id}/cluster")
def coach_cluster(coach_id: str, db: Session = Depends(get_db), _=Depends(require_api_key)):
    cluster = db.query(ClusterAssignment).filter(ClusterAssignment.coach_id == coach_id).order_by(ClusterAssignment.created_at.desc()).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="cluster not found")
    return {"coach_id": cluster.coach_id, "cluster_id": cluster.cluster_id, "label": cluster.cluster_label, "created_at": cluster.created_at}


@app.get("/coaches/{coach_id}/risk")
def coach_risk(coach_id: str, db: Session = Depends(get_db), _=Depends(require_api_key)):
    c = db.query(Coach).filter(Coach.coach_id == coach_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="coach not found")
    pred = db.query(Prediction).filter(Prediction.coach_id == coach_id).order_by(Prediction.created_at.desc()).first()
    if not pred:
        raise HTTPException(status_code=404, detail="prediction not found")
    risk = risk_from(pred.predicted_days_to_maintenance, c.condition_score or 0, c.usage_hours or 0, c.repair_count or 0, c.inspection_score or 0)
    return {"coach_id": coach_id, "risk": risk}


@app.get("/maintenance/high-risk")
def high_risk(db: Session = Depends(get_db), _=Depends(optional_api_key)):
    alerts = db.query(Alert).filter(Alert.alert_level.in_(["HIGH", "CRITICAL"]))
    rows = []
    for a in alerts:
        rows.append({"coach_id": a.coach_id, "level": a.alert_level, "message": a.message, "created_at": a.created_at})
    return rows


@app.get("/maintenance/due-soon")
def due_soon(days: int = 14, db: Session = Depends(get_db), _=Depends(optional_api_key)):
    preds = db.query(Prediction).filter(Prediction.predicted_days_to_maintenance <= days).all()
    return [{"coach_id": p.coach_id, "predicted_days": p.predicted_days_to_maintenance, "created_at": p.created_at} for p in preds]


@app.get("/analytics/clusters")
def analytics_clusters(db: Session = Depends(get_db), _=Depends(optional_api_key)):
    rows = db.query(ClusterAssignment.cluster_id).all()
    counts = {}
    for (cid,) in rows:
        counts[cid] = counts.get(cid, 0) + 1
    return counts


@app.get("/analytics/summary", response_model=AnalyticsSummary)
def analytics_summary(db: Session = Depends(get_db), _=Depends(optional_api_key)):
    total = db.query(Coach).count()
    operational = db.query(Coach).filter(Coach.operational_status == "operational").count()
    # average condition score
    cond_rows = db.query(Coach.condition_score).filter(Coach.condition_score != None).all()
    cond_scores = [r[0] for r in cond_rows if r and r[0] is not None]
    avg_cond = float(sum(cond_scores) / len(cond_scores)) if cond_scores else 0.0
    # simple counts
    high = db.query(Alert).filter(Alert.alert_level == "HIGH").count()
    critical = db.query(Alert).filter(Alert.alert_level == "CRITICAL").count()
    requiring = db.query(Prediction).filter(Prediction.predicted_days_to_maintenance <= 30).count()
    return AnalyticsSummary(
        total_coaches=total,
        operational=operational,
        requiring_maintenance=requiring,
        high_risk=high,
        critical_risk=critical,
        average_condition=avg_cond,
    )


@app.post("/maintenance/request")
def create_maintenance_request(req: MaintenanceRequestIn, db: Session = Depends(get_db), _=Depends(optional_api_key)):
    logger.info("========== Dashboard maintenance request received for coach %s from %s ==========", req.coach_id, req.requested_by)

    mr = MaintenanceRequest(coach_id=req.coach_id, requested_by=req.requested_by, notes=req.notes)
    db.add(mr)
    db.commit()
    db.refresh(mr)
    logger.info("Maintenance request persisted to DB: id=%s coach=%s status=%s", mr.id, mr.coach_id, mr.status)

    # --- Caspian notification (proactive initiate) ---
    logger.info("Attempting Caspian notification via send_caspian_notification()...")
    notification = send_caspian_notification(req.coach_id, req.requested_by, req.notes or "")
    logger.info("Notification result: status=%s", notification.get("status"))

    return {
        "id": mr.id,
        "coach_id": mr.coach_id,
        "requested_by": mr.requested_by,
        "notes": mr.notes,
        "status": mr.status,
        "created_at": mr.created_at,
        "notification_attempted": True,
        "notification_status": "success" if notification.get("status") else "failed",
        "notification_message": notification.get("error") or "Notification delivered via Caspian",
        "notification_channels": notification.get("channels", {}),
    }
