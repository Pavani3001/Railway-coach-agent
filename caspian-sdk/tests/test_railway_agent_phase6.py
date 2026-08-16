from agent.railway_agent import resolve_runtime_status


def test_resolve_runtime_status_when_ready():
    status = resolve_runtime_status({
        "CASPIAN_API_KEY": "key",
        "APP_API_KEY": "app-key",
        "TELEGRAM_BOT_TOKEN": "abc:123",
        "EMAIL_USERNAME": "railway-agent",
    })
    assert status["missing_required"] == []
    assert status["telegram_enabled"] is True
    assert status["email_enabled"] is True


def test_resolve_runtime_status_when_missing_env():
    status = resolve_runtime_status({})
    assert "CASPIAN_API_KEY" in status["missing_required"]
    assert "APP_API_KEY" in status["missing_required"]
    assert status["telegram_enabled"] is False
    assert status["email_enabled"] is True
