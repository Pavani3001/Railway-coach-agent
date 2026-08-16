"""
Alert Service for Proactive Maintenance Alerts

Handles delivery of HIGH and CRITICAL risk alerts to operations teams
via Caspian SDK connections.
"""

from __future__ import annotations

from sqlalchemy.orm import Session
from database.models import Alert


def build_alert_message(coach_id: str, alert_level: str, message: str) -> str:
    """
    Format an alert message for delivery.
    
    Args:
        coach_id: The coach identifier
        alert_level: Alert level (HIGH, CRITICAL, etc.)
        message: The alert message text
        
    Returns:
        Formatted alert string
    """
    return f"ALERT [{alert_level}] coach {coach_id}: {message}"


def send_unsent_alerts(client, session: Session, connection_id: str, recipient: str) -> int:
    """
    Send all unsent alerts from the database via Caspian SDK.
    
    Args:
        client: CommClient instance for sending messages
        session: SQLAlchemy session for database access
        connection_id: Caspian connection ID for alert routing
        recipient: Recipient identifier (email, user ID, etc.)
        
    Returns:
        Number of alerts successfully sent
    """
    try:
        alerts = session.query(Alert).filter(Alert.sent == False).all()
        if not alerts:
            return 0
            
        sent_count = 0
        for alert in alerts:
            text = build_alert_message(
                alert.coach_id,
                alert.alert_level,
                alert.message
            )
            try:
                client.initiate(connection_id, recipient, text)
                alert.sent = True
                session.add(alert)
                session.commit()
                sent_count += 1
            except Exception as e:
                print(f"Failed to send alert {alert.id}: {e}")
                continue
        
        return sent_count
    finally:
        pass
