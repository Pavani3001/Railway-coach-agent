"""Create the database schema and import `data/coaches.csv` into the `coaches` table.

Run: python database/init_db.py
"""
from __future__ import annotations

import csv
import os
from datetime import datetime

from sqlalchemy.orm import Session

from .database import engine, get_session
from .models import Base, Coach

CSV_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "coaches.csv")


def create_schema() -> None:
    Base.metadata.create_all(bind=engine)


def import_coaches(session: Session, csv_path: str = CSV_PATH) -> int:
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"{csv_path} not found — run data/generate_coaches.py to create it")
    inserted = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Parse and coerce types
            try:
                last_date = datetime.fromisoformat(row.get("last_maintenance_date") or "1970-01-01").date()
            except Exception:
                last_date = None
            coach = Coach(
                coach_id=row.get("coach_id"),
                coach_type=row.get("coach_type"),
                age_years=int(row.get("age_years") or 0),
                mileage_km=int(row.get("mileage_km") or 0),
                usage_hours=int(row.get("usage_hours") or 0),
                trips_completed=int(row.get("trips_completed") or 0),
                last_maintenance_date=last_date,
                maintenance_count=int(row.get("maintenance_count") or 0),
                repair_count=int(row.get("repair_count") or 0),
                component_failure_count=int(row.get("component_failure_count") or 0),
                condition_score=int(row.get("condition_score") or 0),
                brake_condition=int(row.get("brake_condition") or 0),
                engine_condition=int(row.get("engine_condition") or 0),
                electrical_condition=int(row.get("electrical_condition") or 0),
                wheel_condition=int(row.get("wheel_condition") or 0),
                inspection_score=int(row.get("inspection_score") or 0),
                current_location=row.get("current_location"),
                operational_status=row.get("operational_status"),
            )
            session.add(coach)
            inserted += 1
        session.commit()
    return inserted


def main() -> None:
    create_schema()
    sess = get_session()
    try:
        count = import_coaches(sess)
        print(f"Imported {count} coaches into the database")
    finally:
        sess.close()


if __name__ == "__main__":
    main()
