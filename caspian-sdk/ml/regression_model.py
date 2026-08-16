from __future__ import annotations

import os
from typing import Tuple

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor


class RegressionModel:
    def __init__(self, n_estimators: int = 100, random_state: int = 42):
        self.model = RandomForestRegressor(n_estimators=n_estimators, random_state=random_state)

    def train(self, X, y) -> None:
        self.model.fit(X, y)

    def predict(self, X) -> Tuple[np.ndarray, np.ndarray]:
        # Return mean prediction and approximate uncertainty (std across trees)
        preds = np.stack([t.predict(X) for t in self.model.estimators_], axis=0)
        mean = preds.mean(axis=0)
        std = preds.std(axis=0)
        return mean, std

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump(self.model, path)

    @classmethod
    def load(cls, path: str) -> "RegressionModel":
        inst = cls()
        inst.model = joblib.load(path)
        return inst
