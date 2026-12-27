from hashlib import sha256
from pathlib import Path

import pandas as pd
from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.db import Run
from src.features import FEATURES
from src.model import MODEL_LABELS, Predictor
from src.schemas import Experiment, Prediction, PredictionRequest


def register(db: Session, p: Predictor, path: Path) -> None:
    version = "llimllib+ESPN / baseline sha256:" + sha256(path.read_bytes()).hexdigest()
    for name in p.available_models():
        exp = Experiment(
            id=name,
            label=MODEL_LABELS[name],
            version=p.model_version(name),
            parameters=p.metrics["parameters"][name],
            dataset_version=version,
            train_games=p.metrics["train_games"],
            validation=p.metrics["validation"][name],
            test=p.metrics["test"][name],
        )
        db.merge(Run(id=name, metadata_json=exp.model_dump(mode="json")))
    db.commit()


def infer(payload: PredictionRequest, predictor: Predictor) -> Prediction:
    model = predictor.available_models().get(payload.model_id)
    if model is None:
        raise HTTPException(
            status_code=422, detail="model_id: choose an available model from /models"
        )
    for field in ("home_team_id", "away_team_id"):
        if getattr(payload, field) not in predictor.teams:
            raise HTTPException(status_code=422, detail=f"{field}: unknown NBA team ID")
    window = next(
        (
            window
            for window in predictor.windows
            if window.first_game_date <= payload.game_date <= window.last_game_date
        ),
        None,
    )
    if window is None:
        raise HTTPException(
            status_code=422,
            detail="game_date: date outside the supported windows listed at /health",
        )

    values = predictor.history.features(
        window.season, payload.home_team_id, payload.away_team_id, payload.game_date
    )
    features = pd.DataFrame([values], columns=list(FEATURES))
    probability = float(model.predict_proba(features)[0, 1])
    return Prediction(
        home_win_probability=probability,
        away_win_probability=1 - probability,
        model_id=payload.model_id,
        model_version=predictor.model_version(payload.model_id),
        season=window.season,
        game_type="regular_season",
        stats_through=predictor.history.stats_through(window.season, payload.game_date),
    )
