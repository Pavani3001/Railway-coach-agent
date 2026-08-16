from __future__ import annotations

import os
from typing import Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


class ClusteringModel:
    def __init__(self, random_state: int = 42):
        self.model: KMeans | None = None
        self.random_state = random_state

    def choose_k(self, X: pd.DataFrame, min_k: int = 2, max_k: int = 6) -> int:
        best_k = min_k
        best_score = -1.0
        for k in range(min_k, max_k + 1):
            km = KMeans(n_clusters=k, random_state=self.random_state)
            labels = km.fit_predict(X)
            if len(np.unique(labels)) <= 1:
                continue
            score = silhouette_score(X, labels)
            if score > best_score:
                best_score = score
                best_k = k
        return best_k

    def train(self, X: pd.DataFrame, k: int | None = None) -> None:
        if k is None:
            k = self.choose_k(X)
        self.model = KMeans(n_clusters=k, random_state=self.random_state)
        self.model.fit(X)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("Clustering model not trained")
        return self.model.predict(X)

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump(self.model, path)

    @classmethod
    def load(cls, path: str) -> "ClusteringModel":
        inst = cls()
        inst.model = joblib.load(path)
        return inst
