from __future__ import annotations

from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel


class CoachSummary(BaseModel):
    coach_id: str
    coach_type: Optional[str]
    condition_score: Optional[int]
    operational_status: Optional[str]
    cluster_id: Optional[int]
    predicted_days_to_maintenance: Optional[float]
    risk: Optional[str]


class CoachDetail(BaseModel):
    coach_id: str
    coach_type: Optional[str]
    age_years: Optional[int]
    mileage_km: Optional[int]
    usage_hours: Optional[int]
    trips_completed: Optional[int]
    last_maintenance_date: Optional[datetime]
    maintenance_count: Optional[int]
    repair_count: Optional[int]
    component_failure_count: Optional[int]
    condition_score: Optional[int]
    brake_condition: Optional[int]
    engine_condition: Optional[int]
    electrical_condition: Optional[int]
    wheel_condition: Optional[int]
    inspection_score: Optional[int]
    current_location: Optional[str]
    operational_status: Optional[str]
    latest_prediction: Optional[dict]
    latest_cluster: Optional[dict]
    risk: Optional[str]


class MaintenanceRequestIn(BaseModel):
    coach_id: str
    requested_by: str
    notes: Optional[str]


class MaintenanceRequestOut(BaseModel):
    id: int
    coach_id: str
    requested_by: str
    notes: Optional[str]
    status: str
    created_at: datetime


class AnalyticsSummary(BaseModel):
    total_coaches: int
    operational: int
    requiring_maintenance: int
    high_risk: int
    critical_risk: int
    average_condition: float
