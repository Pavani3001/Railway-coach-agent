from __future__ import annotations

def risk_from(predicted_days: float, condition_score: float, usage_hours: float, repair_count: int, inspection_score: float) -> str:
    """Return risk category based on combined signals.

    Lower predicted_days (sooner maintenance), lower condition_score, high usage,
    and many repairs increase risk.
    """
    score = 0.0
    # urgency component (inverse of days)
    score += max(0.0, (30.0 - predicted_days) / 30.0) * 3.0
    # condition component (lower is worse)
    score += (100.0 - condition_score) / 100.0 * 3.0
    # usage component
    score += min(1.0, usage_hours / 10000.0) * 2.0
    # repairs
    score += min(1.0, repair_count / 10.0) * 2.0
    # inspection reduces risk
    score -= inspection_score / 100.0 * 1.5

    # normalize roughly to 0..6
    if score < 1.5:
        return "LOW"
    if score < 3.0:
        return "MEDIUM"
    if score < 4.5:
        return "HIGH"
    return "CRITICAL"
