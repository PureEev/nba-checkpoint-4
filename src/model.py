"""Predictor artifact shared by training and the local API."""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from sklearn.base import ClassifierMixin

from src.features import MatchHistory

ARTIFACT_PATH = Path(__file__).resolve().parents[1] / "data/processed/nba_baseline.joblib"
DEFAULT_MODEL = "logistic"
MODEL_LABELS = {
    "logistic": "Логистическая регрессия",
    "random_forest": "Случайный лес",
    "gradient_boosting": "Градиентный бустинг",
    "nearest_neighbors": "Метод ближайших соседей",
}
MODEL_VERSIONS = {
    "random_forest": "nba-random-forest-v1",
    "gradient_boosting": "nba-gradient-boosting-v1",
    "nearest_neighbors": "nba-nearest-neighbors-v1",
}


@dataclass
class PredictionWindow:
    season: int
    first_game_date: date
    last_game_date: date


@dataclass
class Predictor:
    model: ClassifierMixin
    history: MatchHistory
    version: str
    windows: tuple[PredictionWindow, ...]
    teams: dict[str, str]
    metrics: dict[str, Any]
    other_models: dict[str, ClassifierMixin] = field(default_factory=dict)

    def available_models(self) -> dict[str, ClassifierMixin]:
        return {DEFAULT_MODEL: self.model, **getattr(self, "other_models", {})}

    def model_version(self, model_id: str) -> str:
        return self.version if model_id == DEFAULT_MODEL else MODEL_VERSIONS[model_id]
