from agent.railway_agent import parse_user_query


def test_parse_status_query():
    result = parse_user_query("status MC-001")
    assert result["intent"] == "status"
    assert result["coach_id"] == "MC-001"


def test_parse_risk_query():
    result = parse_user_query("what is the risk of MC-007?")
    assert result["intent"] == "risk"
    assert result["coach_id"] == "MC-007"


def test_parse_due_soon_query():
    result = parse_user_query("which coaches are due for maintenance soon?")
    assert result["intent"] == "due_soon"


def test_parse_summary_query():
    result = parse_user_query("give me a maintenance summary")
    assert result["intent"] == "summary"
