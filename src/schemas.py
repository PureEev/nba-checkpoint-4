from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from src.model import DEFAULT_MODEL, PredictionWindow


class PredictionRequest(BaseModel):
    home_team_id: Annotated[str, Field(pattern=r"^[0-9]{10}$", examples=["1610612760"])]
    away_team_id: Annotated[str, Field(pattern=r"^[0-9]{10}$", examples=["1610612745"])]
    game_date: Annotated[date, Field(examples=["2025-10-21"])]
    model_id: str = DEFAULT_MODEL

    @field_validator("away_team_id")
    @classmethod
    def different_teams(cls, value: str, info: ValidationInfo) -> str:
        if info.data.get("home_team_id") == value:
            raise ValueError("home_team_id and away_team_id must differ")
        return value

    @field_validator("game_date", mode="before")
    @classmethod
    def calendar_date(cls, value: object) -> date:
        if isinstance(value, str):
            parsed = date.fromisoformat(value)
            if value == parsed.isoformat():
                return parsed
        raise ValueError("game_date must be YYYY-MM-DD")


class Prediction(BaseModel):
    home_win_probability: float
    away_win_probability: float
    model_id: str
    model_version: str
    season: int
    game_type: Literal["regular_season"]
    stats_through: date | None


class Score(BaseModel):
    games: int
    log_loss: float
    brier: float


class Metrics(BaseModel):
    validation: Score
    test: Score


class Experiment(Metrics):
    id: str
    label: str
    version: str
    parameters: dict[str, int | float]
    dataset_version: str
    train_games: int
    status: Literal["completed"] = "completed"
    game_type: Literal["regular_season"] = "regular_season"
    validation_season: int = 2025
    test_season: int = 2026


class Catalog(BaseModel):
    recommended_model: str
    test_season: int
    constant_baseline: Score
    models: list[Experiment]


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    model_version: str
    prediction_windows: tuple[PredictionWindow, ...]


class Info(BaseModel):
    purpose: str
    models: list[str]


class Record(BaseModel):
    id: int
    created_at: datetime
    elapsed_ms: float
    payload: PredictionRequest
    result: Prediction


class Stats(BaseModel):
    count: int
    p50_ms: float | None
    p95_ms: float | None
