from database.database import SessionLocal
from database.models import Alert, Base
from services.alert_service import build_alert_message, send_unsent_alerts


class DummyClient:
    def __init__(self):
        self.sent = []

    def initiate(self, connection_id, recipient, text):
        self.sent.append({"connection_id": connection_id, "recipient": recipient, "text": text})
        return {"ok": True}


def test_build_alert_message():
    msg = build_alert_message("MC-011", "CRITICAL", "Condition score fell below threshold")
    assert "MC-011" in msg
    assert "CRITICAL" in msg
    assert "Condition score fell below threshold" in msg


def test_send_unsent_alerts_marks_as_sent():
    Base.metadata.create_all(bind=SessionLocal.kw["bind"])
    session = SessionLocal()
    try:
        session.query(Alert).delete()
        alert = Alert(coach_id="MC-099", alert_level="HIGH", message="High risk detected", sent=False)
        session.add(alert)
        session.commit()
        client = DummyClient()

        sent = send_unsent_alerts(client, session=session, connection_id="conn-1", recipient="ops-team")

        assert sent == 1
        updated = session.query(Alert).filter(Alert.id == alert.id).one()
        assert updated.sent is True
        assert client.sent[0]["recipient"] == "ops-team"
    finally:
        session.close()
