from __future__ import annotations

import joblib
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from database.database import get_session
from database.models import Coach, Prediction, ClusterAssignment, Alert
from ml.risk_engine import risk_from


MODELS_DIR = "ml/models"


def _load_models():
    scaler = joblib.load(f"{MODELS_DIR}/scaler.joblib")
    reg = joblib.load(f"{MODELS_DIR}/regressor.joblib")
    scaler_c = joblib.load(f"{MODELS_DIR}/scaler_cluster.joblib")
    kmeans = joblib.load(f"{MODELS_DIR}/kmeans.joblib")
    return scaler, reg, scaler_c, kmeans


def _predict_from_model(reg, scaler, row_features):
    import numpy as np

    X = row_features.reshape(1, -1)
    Xs = scaler.transform(X)
    preds = np.stack([t.predict(Xs) for t in reg.estimators_], axis=0)
    mean = float(preds.mean(axis=0)[0])
    std = float(preds.std(axis=0)[0])
    return mean, std


def run_predictions(dry_run: bool = False) -> None:
    scaler, reg, scaler_c, kmeans = _load_models()
    session: Session = get_session()
    try:
        coaches = session.query(Coach).all()
        for c in coaches:
            # build numeric feature vector to match training
            days_since = (
                (datetime.utcnow().date() - c.last_maintenance_date).days
                if c.last_maintenance_date
                else 9999
            )
            numeric = [
                float(c.age_years or 0),
                float(c.mileage_km or 0),
                float(c.usage_hours or 0),
                float(c.trips_completed or 0),
                float(c.maintenance_count or 0),
                float(c.repair_count or 0),
                float(c.component_failure_count or 0),
                float(c.condition_score or 0),
                float(c.brake_condition or 0),
                float(c.engine_condition or 0),
                float(c.electrical_condition or 0),
                float(c.wheel_condition or 0),
                float(c.inspection_score or 0),
                float(days_since),
            ]
            import numpy as np

            arr = np.array(numeric, dtype=float)
            predicted_days, std = _predict_from_model(reg, scaler, arr)

            # cluster features
            cluster_feats = np.array(
                [
                    float(c.mileage_km or 0),
                    float(c.usage_hours or 0),
                    float(c.condition_score or 0),
                    float(c.repair_count or 0),
                    float(c.maintenance_count or 0),
                    float(c.inspection_score or 0),
                ],
                dtype=float,
            ).reshape(1, -1)
            cluster_scaled = scaler_c.transform(cluster_feats)
            cluster_id = int(kmeans.predict(cluster_scaled)[0])

            risk = risk_from(predicted_days, float(c.condition_score or 0), float(c.usage_hours or 0), int(c.repair_count or 0), float(c.inspection_score or 0))

            if not dry_run:
                # persist prediction
                p = Prediction(
                    coach_id=c.coach_id,
                    predicted_days_to_maintenance=predicted_days,
                    predicted_urgency=1.0 / (predicted_days + 1.0),
                    confidence=std,
                )
                session.add(p)
                # persist cluster
                ca = ClusterAssignment(coach_id=c.coach_id, cluster_id=cluster_id, cluster_label=f"cluster-{cluster_id}")
                session.add(ca)

                # create alert for HIGH/CRITICAL if no recent alert of same level
                if risk in ("HIGH", "CRITICAL"):
                    cutoff = datetime.utcnow() - timedelta(days=7)
                    existing = (
                        session.query(Alert)
                        .filter(Alert.coach_id == c.coach_id)
                        .filter(Alert.alert_level == risk)
                        .filter(Alert.created_at >= cutoff)
                        .first()
                    )
                    if not existing:
                        msg = f"Coach {c.coach_id} classified as {risk} risk (pred_days={predicted_days:.1f}, condition={c.condition_score})"
                        alert = Alert(coach_id=c.coach_id, alert_level=risk, message=msg, sent=False)
                        session.add(alert)

        if not dry_run:
            session.commit()
            print(f"Processed {len(coaches)} coaches — predictions, clusters, and alerts persisted.")
        else:
            print(f"Dry run: would process {len(coaches)} coaches")
    finally:
        session.close()


if __name__ == "__main__":
    run_predictions(dry_run=False)
