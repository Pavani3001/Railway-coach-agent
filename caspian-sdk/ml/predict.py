from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from typing import Dict

from .risk_engine import risk_from


MODELS_DIR = "ml/models"


def _load_models():
    scaler = joblib.load(f"{MODELS_DIR}/scaler.joblib")
    reg = joblib.load(f"{MODELS_DIR}/regressor.joblib")
    scaler_c = joblib.load(f"{MODELS_DIR}/scaler_cluster.joblib")
    kmeans = joblib.load(f"{MODELS_DIR}/kmeans.joblib")
    return scaler, reg, scaler_c, kmeans


def predict_coach(feature_row: pd.Series) -> Dict:
    """Return prediction, uncertainty, cluster, and risk for a single coach feature row."""
    scaler, reg, scaler_c, kmeans = _load_models()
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
    X = feature_row[numeric].astype(float).fillna(0.0).values.reshape(1, -1)
    Xs = scaler.transform(X)
    # predict via loaded RandomForest
    preds = np.stack([t.predict(Xs) for t in reg.estimators_], axis=0)
    mean = float(preds.mean(axis=0)[0])
    std = float(preds.std(axis=0)[0])

    # cluster
    cluster_feats = ["mileage_km", "usage_hours", "condition_score", "repair_count", "maintenance_count", "inspection_score"]
    Xc = feature_row[cluster_feats].astype(float).fillna(0.0).values.reshape(1, -1)
    Xc_s = scaler_c.transform(Xc)
    cluster_id = int(kmeans.predict(Xc_s)[0])

    risk = risk_from(mean, float(feature_row.get("condition_score", 50.0)), float(feature_row.get("usage_hours", 0.0)), int(feature_row.get("repair_count", 0)), float(feature_row.get("inspection_score", 50.0)))

    return {
        "predicted_days_to_maintenance": mean,
        "confidence_std": std,
        "cluster_id": cluster_id,
        "risk": risk,
    }
