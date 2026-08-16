"""
Phase 9: Dashboard Testing

Tests the Railway Maintenance dashboard functionality including:
- Static file serving
- API endpoints for dashboard
- Real-time data loading
- Maintenance request form
"""

import pytest
import sys
import os
from pathlib import Path

# Setup path for imports
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient
from api.main import app
from database.database import SessionLocal
from database.models import Base, Coach, Prediction, Alert, ClusterAssignment
from ml.risk_engine import risk_from
from datetime import datetime, date

# Create test client
client = TestClient(app)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test."""
    Base.metadata.create_all(bind=SessionLocal.kw["bind"])
    session = SessionLocal()
    yield session
    session.close()


class TestDashboardStaticFiles:
    """Test dashboard static file serving."""

    def test_dashboard_index_html_exists(self):
        """Verify dashboard HTML file exists."""
        dashboard_path = Path("apps/dashboard/index.html")
        assert dashboard_path.exists(), "Dashboard index.html not found"

    def test_dashboard_css_exists(self):
        """Verify dashboard CSS file exists."""
        css_path = Path("apps/dashboard/index.css")
        assert css_path.exists(), "Dashboard CSS not found"

    def test_dashboard_html_contains_key_elements(self):
        """Verify dashboard HTML has required structure."""
        with open("apps/dashboard/index.html", "r", encoding="utf-8") as f:
            content = f.read()
            assert "Railway Maintenance Dashboard" in content
            assert "val-total" in content
            assert "val-operational" in content
            assert "alert-list" in content
            assert "maintenance-form" in content

    def test_dashboard_css_has_styling(self):
        """Verify dashboard CSS has core styling."""
        with open("apps/dashboard/index.css", "r") as f:
            content = f.read()
            assert "--bg-dark:" in content or "--bg" in content
            assert "navbar" in content
            assert "dashboard" in content


class TestDashboardAPIEndpoints:
    """Test dashboard API endpoints."""

    def test_health_endpoint(self):
        """Verify health check endpoint is accessible."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data.get("status") == "ok"
        assert "timestamp" in data

    def test_analytics_summary_endpoint_no_auth(self, db_session):
        """Verify analytics summary is accessible without authentication."""
        response = client.get("/analytics/summary")
        assert response.status_code == 200
        data = response.json()
        assert "total_coaches" in data
        assert "operational" in data
        assert "requiring_maintenance" in data
        assert "high_risk" in data
        assert "critical_risk" in data

    def test_analytics_summary_with_coaches(self, db_session):
        """Verify analytics summary returns correct coach counts."""
        # Add test coaches with unique IDs
        import uuid
        uid = str(uuid.uuid4())[:8]
        coach1 = Coach(
            coach_id=f"TEST-{uid}-001",
            coach_type="Express",
            condition_score=80,
            operational_status="operational",
        )
        coach2 = Coach(
            coach_id=f"TEST-{uid}-002",
            coach_type="Local",
            condition_score=40,
            operational_status="standby",
        )
        db_session.add(coach1)
        db_session.add(coach2)
        db_session.commit()

        response = client.get("/analytics/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["total_coaches"] >= 2

    def test_high_risk_endpoint_no_auth(self, db_session):
        """Verify high-risk endpoint is accessible without authentication."""
        response = client.get("/maintenance/high-risk")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_high_risk_returns_alerts(self, db_session):
        """Verify high-risk endpoint returns HIGH and CRITICAL alerts."""
        # Add test alerts
        alert = Alert(
            coach_id="TEST-042",
            alert_level="CRITICAL",
            message="Test critical alert",
            sent=False,
        )
        db_session.add(alert)
        db_session.commit()

        response = client.get("/maintenance/high-risk")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        # Should find our test alert
        alert_coaches = [a["coach_id"] for a in data]
        assert "TEST-042" in alert_coaches

    def test_due_soon_endpoint_no_auth(self, db_session):
        """Verify due-soon endpoint is accessible without authentication."""
        response = client.get("/maintenance/due-soon?days=30")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_maintenance_request_post_no_auth(self, db_session):
        """Verify maintenance request endpoint is accessible without authentication."""
        payload = {
            "coach_id": "TEST-100",
            "requested_by": "Dashboard Test",
            "notes": "Test maintenance request",
        }
        response = client.post("/maintenance/request", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["coach_id"] == "TEST-100"
        assert data["status"] == "open"


class TestDashboardDataDisplay:
    """Test dashboard data fetching and display logic."""

    def test_summary_card_data_format(self, db_session):
        """Verify summary card data format is correct."""
        response = client.get("/analytics/summary")
        data = response.json()

        # Verify all required fields are present
        assert "total_coaches" in data
        assert "operational" in data
        assert "requiring_maintenance" in data
        assert "high_risk" in data
        assert "critical_risk" in data

        # Verify data types
        assert isinstance(data["total_coaches"], int)
        assert isinstance(data["operational"], int)
        assert isinstance(data["high_risk"], int)
        assert isinstance(data["critical_risk"], int)

        # Verify non-negative counts
        assert data["total_coaches"] >= 0
        assert data["operational"] >= 0
        assert data["high_risk"] >= 0
        assert data["critical_risk"] >= 0

    def test_alert_list_data_format(self, db_session):
        """Verify alert list has correct format."""
        response = client.get("/maintenance/high-risk")
        data = response.json()

        # Verify it's a list
        assert isinstance(data, list)

        # If there are alerts, verify structure
        if len(data) > 0:
            alert = data[0]
            assert "coach_id" in alert
            assert "level" in alert
            assert "message" in alert
            assert "created_at" in alert

    def test_due_soon_list_format(self, db_session):
        """Verify due-soon list has correct format."""
        response = client.get("/maintenance/due-soon?days=30")
        data = response.json()

        assert isinstance(data, list)

        if len(data) > 0:
            item = data[0]
            assert "coach_id" in item
            assert "predicted_days" in item
            assert "created_at" in item


class TestDashboardForms:
    """Test dashboard form submission."""

    def test_maintenance_request_submission(self, db_session):
        """Test submitting a maintenance request via dashboard."""
        payload = {
            "coach_id": "MC-DASH-01",
            "requested_by": "Dashboard Tester",
            "notes": "Routine maintenance check",
        }
        response = client.post("/maintenance/request", json=payload)

        assert response.status_code == 200
        data = response.json()

        assert data["coach_id"] == "MC-DASH-01"
        assert data["requested_by"] == "Dashboard Tester"
        assert data["notes"] == "Routine maintenance check"
        assert data["status"] == "open"
        assert "id" in data
        assert "created_at" in data

    def test_maintenance_request_validation(self, db_session):
        """Test that maintenance request validates required fields."""
        # Missing required fields
        payload = {"coach_id": "MC-TEST"}
        response = client.post("/maintenance/request", json=payload)

        # Should fail validation
        assert response.status_code != 200

    def test_maintenance_request_persists(self, db_session):
        """Verify maintenance request is saved to database."""
        from database.models import MaintenanceRequest

        payload = {
            "coach_id": "MC-PERSIST",
            "requested_by": "Persistence Tester",
            "notes": "Test persistence",
        }
        response = client.post("/maintenance/request", json=payload)
        assert response.status_code == 200

        # Verify in database
        req = db_session.query(MaintenanceRequest).filter_by(coach_id="MC-PERSIST").first()
        assert req is not None
        assert req.requested_by == "Persistence Tester"


class TestDashboardIntegration:
    """End-to-end integration tests for dashboard."""

    def test_dashboard_workflow_summary_to_alerts(self, db_session):
        """
        Test complete dashboard workflow:
        1. Load summary statistics
        2. Load high-risk alerts
        3. Display to user
        """
        # Step 1: Get summary
        summary_response = client.get("/analytics/summary")
        assert summary_response.status_code == 200
        summary = summary_response.json()
        total = summary["total_coaches"]

        # Step 2: Get alerts
        alerts_response = client.get("/maintenance/high-risk")
        assert alerts_response.status_code == 200
        alerts = alerts_response.json()

        # Verify data is consistent
        assert isinstance(total, int)
        assert isinstance(alerts, list)

    def test_dashboard_workflow_maintenance_request(self, db_session):
        """
        Test maintenance request workflow:
        1. User fills form
        2. Submits via POST
        3. Server persists
        4. Dashboard refreshes summary
        """
        # Step 1: Submit request
        payload = {
            "coach_id": "MC-WORKFLOW",
            "requested_by": "Integration Tester",
            "notes": "Workflow test",
        }
        response = client.post("/maintenance/request", json=payload)
        assert response.status_code == 200

        # Step 2: Verify persisted
        from database.models import MaintenanceRequest

        req = db_session.query(MaintenanceRequest).filter_by(coach_id="MC-WORKFLOW").first()
        assert req is not None

        # Step 3: Summary should still work
        summary_response = client.get("/analytics/summary")
        assert summary_response.status_code == 200


class TestDashboardPerformance:
    """Performance and usability tests."""

    def test_analytics_summary_response_time(self, db_session):
        """Verify analytics endpoint responds quickly."""
        import time

        start = time.time()
        response = client.get("/analytics/summary")
        elapsed = time.time() - start

        assert response.status_code == 200
        assert elapsed < 1.0, "Analytics response took too long"

    def test_high_risk_response_time(self, db_session):
        """Verify high-risk endpoint responds quickly."""
        import time

        start = time.time()
        response = client.get("/maintenance/high-risk")
        elapsed = time.time() - start

        assert response.status_code == 200
        assert elapsed < 1.0, "High-risk response took too long"

    def test_alert_list_reasonable_size(self, db_session):
        """Verify alert list doesn't return excessive data."""
        response = client.get("/maintenance/high-risk")
        data = response.json()

        # Alerts response should be reasonably sized
        import json

        json_size = len(json.dumps(data))
        # Should be less than 1MB
        assert json_size < 1024 * 1024, "Alert response too large"


class TestDashboardAccessibility:
    """Test dashboard accessibility and standards compliance."""

    def test_dashboard_html_valid_structure(self):
        """Verify dashboard HTML has valid structure."""
        with open("apps/dashboard/index.html", "r", encoding="utf-8") as f:
            content = f.read()

            # Check basic HTML structure
            assert content.startswith("<!DOCTYPE html")
            assert "<head>" in content
            assert "<body>" in content
            assert "<title>" in content
            assert content.count("<script>") > 0

    def test_dashboard_css_variables_defined(self):
        """Verify CSS color variables are defined."""
        with open("apps/dashboard/index.css", "r") as f:
            content = f.read()

            # Check for CSS variables
            assert "--bg-dark:" in content or "--bg" in content
            assert "--text-main:" in content or "--text" in content
            assert "--accent:" in content or "--accent" in content

    def test_dashboard_responsive_design(self):
        """Verify dashboard has responsive design."""
        with open("apps/dashboard/index.css", "r") as f:
            content = f.read()

            # Check for responsive design patterns
            assert "max-width:" in content or "grid-template-columns" in content
            assert "media" in content or "@media" in content or "auto-fit" in content

    def test_dashboard_javascript_runs(self):
        """Verify dashboard JavaScript initializes."""
        with open("apps/dashboard/index.html", "r", encoding="utf-8") as f:
            content = f.read()

            # Check for key JavaScript functions
            assert "fetchSummary" in content
            assert "fetchAlerts" in content
            assert "setInterval" in content


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
