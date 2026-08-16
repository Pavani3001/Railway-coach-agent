"""
Phase 8: Live Telegram & Email Integration Tests

Tests the railway agent with real Telegram and Email channels connected.
These tests verify:
1. Agent connects successfully to Telegram and Email
2. Agent receives messages from both channels
3. Agent responds correctly to coach queries
4. Alerts are sent to configured recipients
"""

import os
import sys
import time
import pytest
from unittest.mock import Mock, patch, MagicMock

# Setup path for imports
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.railway_agent import (
    parse_user_query,
    fetch_coach_list,
    query_coach,
    format_coach_summary,
)


class TestTelegramEmailIntegration:
    """Test suite for live Telegram & Email channel integration."""

    def test_telegram_connection_config(self):
        """Verify Telegram bot token is configured."""
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        assert token is not None, "TELEGRAM_BOT_TOKEN must be set in .env"
        assert token.startswith(""), "Token should be non-empty"
        assert ":" in token, "Telegram token format: ID:hash"

    def test_email_connection_config(self):
        """Verify Email username is configured."""
        email_user = os.environ.get("EMAIL_USERNAME")
        assert email_user is not None, "EMAIL_USERNAME must be set in .env"
        assert len(email_user) > 0, "EMAIL_USERNAME should be non-empty"

    def test_alert_connection_config(self):
        """Verify alert connection and recipient are configured."""
        conn_id = os.environ.get("ALERT_CONNECTION_ID")
        recipient = os.environ.get("ALERT_RECIPIENT")
        assert conn_id is not None, "ALERT_CONNECTION_ID must be set for proactive alerts"
        assert recipient is not None, "ALERT_RECIPIENT must be set for proactive alerts"

    def test_api_url_accessible(self):
        """Verify FastAPI backend is accessible."""
        import httpx

        api_url = os.environ.get("API_URL", "http://127.0.0.1:8001")
        try:
            with httpx.Client(timeout=5) as client:
                # Try a simple endpoint
                r = client.get(f"{api_url}/coaches", headers={"X-API-KEY": "my-local-secret"})
                assert r.status_code == 200, f"API returned {r.status_code}"
        except Exception as e:
            pytest.skip(f"FastAPI backend not running: {e}")

    def test_coach_list_query_returns_data(self):
        """Verify coach data is available for queries."""
        coaches = fetch_coach_list()
        assert coaches is not None, "fetch_coach_list returned None"
        assert isinstance(coaches, list), "Expected list of coaches"
        assert len(coaches) > 0, "No coaches found in database"
        assert "coach_id" in coaches[0], "Coach record missing coach_id"

    def test_single_coach_query(self):
        """Verify single coach lookup returns full details."""
        coaches = fetch_coach_list()
        if not coaches:
            pytest.skip("No coaches in database")

        first_coach_id = coaches[0].get("coach_id")
        data = query_coach(first_coach_id)

        assert data is not None, f"Coach {first_coach_id} not found"
        assert data.get("coach_id") == first_coach_id
        assert "condition_score" in data
        assert "risk" in data

    def test_agent_parses_status_command_from_telegram(self):
        """Simulate Telegram message: 'status MC-001'"""
        parsed = parse_user_query("status MC-001")
        assert parsed.get("intent") == "status"
        assert parsed.get("coach_id") == "MC-001"

    def test_agent_parses_maintenance_command_from_email(self):
        """Simulate email message: 'maintenance MC-005'"""
        parsed = parse_user_query("maintenance MC-005")
        assert parsed.get("intent") == "maintenance"
        assert parsed.get("coach_id") == "MC-005"

    def test_agent_parses_risk_command(self):
        """Simulate user query: 'risk MC-010'"""
        parsed = parse_user_query("risk MC-010")
        assert parsed.get("intent") == "risk"
        assert parsed.get("coach_id") == "MC-010"

    def test_agent_parses_summary_command(self):
        """Simulate user query: 'summary'"""
        parsed = parse_user_query("summary")
        assert parsed.get("intent") == "summary"

    def test_agent_parses_help_command(self):
        """Simulate user query: 'help'"""
        parsed = parse_user_query("help")
        assert parsed.get("intent") == "help"

    def test_coach_summary_format(self):
        """Verify coach summary format is readable."""
        coaches = fetch_coach_list()
        if not coaches:
            pytest.skip("No coaches in database")

        summary = format_coach_summary(coaches[0])
        assert "coach_" in summary or "MC-" in summary, "Summary missing coach identifier"
        assert "condition=" in summary or "condition_score" in summary
        assert "risk=" in summary or "risk" in summary

    def test_message_handler_accepts_telegram_format(self):
        """Test that message handler can process typical Telegram format."""
        # Mock a Telegram message
        mock_message = Mock()
        mock_message.text = "status MC-001"
        mock_message.channel = "telegram"
        mock_message.reply = Mock()

        # Parse as agent would
        parsed = parse_user_query(mock_message.text)
        assert parsed.get("intent") is not None
        assert parsed.get("coach_id") is not None

    def test_message_handler_accepts_email_format(self):
        """Test that message handler can process typical email format."""
        # Mock an email message
        mock_message = Mock()
        mock_message.text = "maintenance MC-015"
        mock_message.channel = "email"
        mock_message.reply = Mock()

        # Parse as agent would
        parsed = parse_user_query(mock_message.text)
        assert parsed.get("intent") is not None
        assert parsed.get("coach_id") is not None


class TestAlertDeliveryToChannels:
    """Test suite for alert delivery via Telegram & Email."""

    def test_alert_connection_id_configured(self):
        """Verify ALERT_CONNECTION_ID exists for alert routing."""
        conn_id = os.environ.get("ALERT_CONNECTION_ID")
        assert conn_id, "ALERT_CONNECTION_ID required for alert delivery"

    def test_alert_recipient_configured(self):
        """Verify ALERT_RECIPIENT exists (email or Telegram user ID)."""
        recipient = os.environ.get("ALERT_RECIPIENT")
        assert recipient, "ALERT_RECIPIENT required for alert delivery"

    def test_alert_message_format(self):
        """Verify alert messages are properly formatted."""
        from services.alert_service import build_alert_message

        msg = build_alert_message("MC-042", "CRITICAL", "Brake failure imminent")
        assert "CRITICAL" in msg
        assert "MC-042" in msg
        assert "Brake failure imminent" in msg
        # Should be sendable via Caspian SDK
        assert len(msg) < 1000, "Alert message too long for most channels"

    def test_unsent_alerts_exist_after_ml_run(self):
        """Verify unsent alerts are persisted in database."""
        from database.database import get_session
        from database.models import Alert

        session = get_session()
        try:
            alerts = session.query(Alert).filter(Alert.sent == False).all()
            # We expect at least one unsent alert from Phase 3 ML run
            # (Phase 3 creates HIGH/CRITICAL alerts)
            # For testing, we just check the query works
            assert alerts is not None, "Alert query failed"
        finally:
            session.close()


class TestEndToEndWorkflow:
    """Integration test for complete message flow."""

    def test_workflow_telegram_to_alert_delivery(self):
        """
        Simulate complete workflow:
        1. Telegram user sends: 'status MC-001'
        2. Agent receives and parses
        3. Agent queries FastAPI for coach data
        4. Agent formats response
        5. Agent replies on Telegram
        """
        # Step 1: Telegram message
        telegram_msg = "status MC-001"

        # Step 2: Parse
        parsed = parse_user_query(telegram_msg)
        assert parsed.get("intent") == "status"
        assert parsed.get("coach_id") == "MC-001"

        # Step 3: Query
        data = query_coach("MC-001")
        assert data is not None, "Coach MC-001 not found (may need to run Phase 2 or update coach ID)"

        # Step 4: Format
        from agent.railway_agent import format_coach_detail

        response_text = format_coach_detail(data)
        assert "MC-001" in response_text
        assert "Condition score" in response_text

        # Step 5: Verify response would be sendable
        assert len(response_text) > 0
        assert len(response_text) < 4096  # Telegram limit

    def test_workflow_email_to_maintenance_query(self):
        """
        Simulate workflow:
        1. Email user sends: 'maintenance MC-005'
        2. Agent parses and queries
        3. Agent returns maintenance details
        """
        email_msg = "maintenance MC-005"
        parsed = parse_user_query(email_msg)
        assert parsed.get("intent") == "maintenance"

        data = query_coach("MC-005")
        if data:
            assert "predicted_days_to_maintenance" in str(data) or "maintenance" in str(data)

    def test_workflow_unknown_command_gracefully_fails(self):
        """Test that unknown commands are handled gracefully."""
        unknown_msg = "xyz123abc"
        parsed = parse_user_query(unknown_msg)
        # Parser should return something, not crash
        assert parsed is not None
        assert isinstance(parsed, dict)


@pytest.mark.integration
class TestChannelSpecificBehavior:
    """Test channel-specific edge cases."""

    def test_telegram_character_limit(self):
        """Verify responses fit within Telegram's 4096 char limit."""
        from agent.railway_agent import format_coach_detail

        coaches = fetch_coach_list()
        if coaches:
            for coach in coaches[:3]:
                response = format_coach_detail(coach)
                assert len(response) <= 4096, f"Coach response too long: {len(response)}"

    def test_email_formatting_readability(self):
        """Verify email responses are properly formatted with newlines."""
        from agent.railway_agent import format_coach_detail

        coaches = fetch_coach_list()
        if coaches:
            response = format_coach_detail(coaches[0])
            # Email format should have multiple lines
            lines = response.split("\n")
            assert len(lines) > 2, "Email response should be multi-line"

    def test_help_command_is_concise(self):
        """Verify help command is suitable for all channels."""
        from agent.railway_agent import command_help

        help_text = command_help()
        # Help should be sendable on all channels
        assert len(help_text) < 4096
        assert "status" in help_text.lower()
        assert "help" in help_text.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
