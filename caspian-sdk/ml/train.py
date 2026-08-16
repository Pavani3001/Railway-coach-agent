from __future__ import annotations

import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .data_preprocessing import load_data, feature_engineering
from .regression_model import RegressionModel
from .clustering_model import ClusteringModel


MODELS_DIR = Path("ml/models")
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def main(csv_path: str = "data/coaches.csv") -> None:
    print("Loading data...")
    df = load_data(csv_path)
    X, y = feature_engineering(df, add_target=True)
    print(f"Features: {X.shape}, target: {None if y is None else y.shape}")

    # scale
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    joblib.dump(scaler, MODELS_DIR / "scaler.joblib")

    # Regression
    print("Training regression model...")
    reg = RegressionModel(n_estimators=100)
    reg.train(X_scaled, y)
    reg.save(str(MODELS_DIR / "regressor.joblib"))

    preds, std = reg.predict(X_scaled)
    mae = mean_absolute_error(y, preds)
    rmse = mean_squared_error(y, preds) ** 0.5
    r2 = r2_score(y, preds)
    print(f"Regression MAE={mae:.2f}, RMSE={rmse:.2f}, R2={r2:.3f}")

    # Clustering
    print("Training clustering model...")
    cluster_features = ["mileage_km", "usage_hours", "condition_score", "repair_count", "maintenance_count", "inspection_score"]
    Xc = df[cluster_features].fillna(0.0)
    # scale clustering features separately
    scaler_c = StandardScaler()
    Xc_scaled = scaler_c.fit_transform(Xc)
    joblib.dump(scaler_c, MODELS_DIR / "scaler_cluster.joblib")

    cm = ClusteringModel()
    cm.train(pd.DataFrame(Xc_scaled, columns=cluster_features))
    cm.save(str(MODELS_DIR / "kmeans.joblib"))

    # Assign labels
    labels = cm.predict(pd.DataFrame(Xc_scaled, columns=cluster_features))
    df["cluster_id"] = labels
    df.to_csv(MODELS_DIR / "coaches_with_clusters.csv", index=False)

    print("Training complete. Models saved to ml/models/")


if __name__ == "__main__":
    main()
