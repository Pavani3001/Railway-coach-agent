"""Generate synthetic railway coach dataset and write to data/coaches.csv.

Run: python data/generate_coaches.py
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta

OUTPUT = "data/coaches.csv"
N = 120
random.seed(42)

def make_row(i: int) -> dict:
    coach_id = f"MC-{i:03d}"
    coach_type = random.choice(["Freight", "Passenger", "Sleeper", "Regional"])
    age_years = random.randint(1, 30)
    # mileage increases with age but with variance
    mileage_km = int(age_years * random.randint(30000, 70000) * (1 + random.uniform(-0.2, 0.2)))
    usage_hours = int(mileage_km / random.uniform(5, 10))
    trips_completed = int(mileage_km / random.uniform(100, 500))
    days_since_last = random.randint(0, 365)
    last_maintenance_date = (date.today() - timedelta(days=days_since_last)).isoformat()
    maintenance_count = max(0, age_years // random.randint(1, 5) + random.randint(0, 5))
    repair_count = max(0, maintenance_count // random.randint(1, 3) + random.randint(0, 4))
    component_failure_count = random.randint(0, repair_count + 3)
    # condition score 0-100: higher is better
    condition_score = max(20, min(100, int(80 - age_years * random.uniform(0.8, 1.5) + random.uniform(-10, 10))))
    # component sub-scores
    brake_condition = max(10, min(100, condition_score + random.randint(-15, 5)))
    engine_condition = max(10, min(100, condition_score + random.randint(-20, 10)))
    electrical_condition = max(10, min(100, condition_score + random.randint(-25, 15)))
    wheel_condition = max(10, min(100, condition_score + random.randint(-20, 10)))
    inspection_score = max(0, min(100, int((condition_score + brake_condition + engine_condition) / 3 + random.uniform(-5, 5))))
    current_location = random.choice(["Depot A", "Depot B", "Depot C", "Line 1", "Line 2", "Yard"])
    operational_status = random.choice(["operational", "maintenance", "out_of_service"])

    return {
        "coach_id": coach_id,
        "coach_type": coach_type,
        "age_years": age_years,
        "mileage_km": mileage_km,
        "usage_hours": usage_hours,
        "trips_completed": trips_completed,
        "last_maintenance_date": last_maintenance_date,
        "maintenance_count": maintenance_count,
        "repair_count": repair_count,
        "component_failure_count": component_failure_count,
        "condition_score": condition_score,
        "brake_condition": brake_condition,
        "engine_condition": engine_condition,
        "electrical_condition": electrical_condition,
        "wheel_condition": wheel_condition,
        "inspection_score": inspection_score,
        "current_location": current_location,
        "operational_status": operational_status,
    }

def main() -> None:
    fieldnames = [
        "coach_id",
        "coach_type",
        "age_years",
        "mileage_km",
        "usage_hours",
        "trips_completed",
        "last_maintenance_date",
        "maintenance_count",
        "repair_count",
        "component_failure_count",
        "condition_score",
        "brake_condition",
        "engine_condition",
        "electrical_condition",
        "wheel_condition",
        "inspection_score",
        "current_location",
        "operational_status",
    ]
    rows = [make_row(i) for i in range(1, N + 1)]
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

    print(f"Wrote {len(rows)} synthetic coaches to {OUTPUT}")

if __name__ == "__main__":
    main()
