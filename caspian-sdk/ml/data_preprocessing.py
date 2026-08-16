from __future__ import annotations

import os
from datetime import datetime
from typing import Tuple

import numpy as np
import pandas as pd


def load_data(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    return df


def feature_engineering(df: pd.DataFrame, add_target: bool = True) -> Tuple[pd.DataFrame, pd.Series | None]:
    df = df.copy()
    # parse dates
    if "last_maintenance_date" in df.columns:
        df["last_maintenance_date"] = pd.to_datetime(df["last_maintenance_date"], errors="coerce")
        df["days_since_maintenance"] = (pd.Timestamp.now().normalize() - df["last_maintenance_date"]).dt.days.fillna(9999)
    else:
        df["days_since_maintenance"] = 9999

    # numeric features
    numeric = [
        "age_years",
        "mileage_km",
        "usage_hours",
        "trips_completed",
        "maintenance_count",
        "repair_count",
        "component_failure_count",
        "condition_score",
        "brake_condition",
        "engine_condition",
        "electrical_condition",
        "wheel_condition",
        "inspection_score",
        "days_since_maintenance",
    ]
    for c in numeric:
        if c not in df.columns:
            df[c] = 0
    X = df[numeric].astype(float).fillna(0.0)

    y = None
    if add_target:
        # synthetic target: days until maintenance computed from condition and history
        # Lower condition and higher repairs/usage => sooner maintenance
        y_raw = (
            (100 - X["condition_score"]) * 0.6
            + X["maintenance_count"] * 5.0
            + X["repair_count"] * 3.0
            + X["component_failure_count"] * 2.0
            + (X["mileage_km"] / 100000.0) * 10.0
            - X["inspection_score"] * 0.2
        )
        # ensure positive days, add noise
        rng = np.random.RandomState(42)
        y = (y_raw + rng.normal(scale=5.0, size=len(y_raw))).clip(lower=1.0)

    return X, y
