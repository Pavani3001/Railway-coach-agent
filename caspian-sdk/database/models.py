from __future__ import annotations

from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Date,
    DateTime,
    Text,
    Boolean,
)
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class Coach(Base):
    __tablename__ = "coaches"
    id = Column(Integer, primary_key=True, autoincrement=True)
    coach_id = Column(String(32), unique=True, index=True, nullable=False)
    coach_type = Column(String(32))
    age_years = Column(Integer)
    mileage_km = Column(Integer)
    usage_hours = Column(Integer)
    trips_completed = Column(Integer)
    last_maintenance_date = Column(Date)
    maintenance_count = Column(Integer)
    repair_count = Column(Integer)
    component_failure_count = Column(Integer)
    condition_score = Column(Integer)
    brake_condition = Column(Integer)
    engine_condition = Column(Integer)
    electrical_condition = Column(Integer)
    wheel_condition = Column(Integer)
    inspection_score = Column(Integer)
    current_location = Column(String(64))
    operational_status = Column(String(32))


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"
    id = Column(Integer, primary_key=True, autoincrement=True)
    coach_id = Column(String(32), index=True)
    date = Column(Date)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class Prediction(Base):
    __tablename__ = "predictions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    coach_id = Column(String(32), index=True)
    predicted_days_to_maintenance = Column(Float)
    predicted_urgency = Column(Float)
    confidence = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)


class ClusterAssignment(Base):
    __tablename__ = "clusters"
    id = Column(Integer, primary_key=True, autoincrement=True)
    coach_id = Column(String(32), index=True)
    cluster_id = Column(Integer)
    cluster_label = Column(String(64))
    created_at = Column(DateTime, default=datetime.utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    coach_id = Column(String(32), index=True)
    alert_level = Column(String(16))
    message = Column(Text)
    sent = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class MaintenanceRequest(Base):
    __tablename__ = "maintenance_requests"
    id = Column(Integer, primary_key=True, autoincrement=True)
    coach_id = Column(String(32), index=True)
    requested_by = Column(String(128))
    notes = Column(Text)
    status = Column(String(32), default="open")
    created_at = Column(DateTime, default=datetime.utcnow)
