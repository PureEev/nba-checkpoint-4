from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal

import joblib
import numpy as np
from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from sqlalchemy import create_engine, delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src import auth
from src import schemas as s
from src.db import DB, Call, Run, url
from src.model import ARTIFACT_PATH, DEFAULT_MODEL, Predictor
from src.service import infer, register

ROOT = Path(__file__).resolve().parents[1]


def predictor(request: Request) -> Predictor:
    return request.app.state.predictor


Model = Annotated[Predictor, Depends(predictor)]


def create_app(artifact_path: Path = ARTIFACT_PATH, database_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        config = Config(str(ROOT / "alembic.ini"))
        config.attributes["url"] = database_url or url()
        command.upgrade(config, "head")
        engine = create_engine(config.attributes["url"], pool_pre_ping=True)
        try:
            app.state.engine = engine
            app.state.predictor = joblib.load(artifact_path)
            with Session(engine) as db:
                register(db, app.state.predictor, artifact_path)
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="NBA Win Probability",
        lifespan=lifespan,
        description="NBA regular season. Obtain a JWT at /token and paste the access_token into Authorize to clear history.",
    )

    @app.get("/info")
    def info(p: Model) -> s.Info:
        return s.Info(
            purpose="Compare four classifiers and estimate NBA regular-season home win probability including overtime. Schedule is not verified.",
            models=list(p.available_models()),
        )

    @app.get("/health", responses={503: {"description": "Database unavailable"}})
    def health(p: Model, db: DB) -> s.Health:
        try:
            db.execute(select(Run.id).limit(1))
        except SQLAlchemyError:
            raise HTTPException(503, "Database unavailable") from None
        return s.Health(model_version=p.version, prediction_windows=p.windows)

    @app.get("/teams")
    def teams(p: Model) -> dict[str, str]:
        return p.teams

    @app.get("/experiments")
    def experiments(db: DB) -> list[s.Experiment]:
        return [
            s.Experiment.model_validate(row)
            for row in db.scalars(select(Run.metadata_json).order_by(Run.id))
        ]

    @app.get("/experiments/{id}/metrics", responses={404: {"description": "Unknown experiment"}})
    def metrics(id: str, db: DB) -> s.Metrics:
        run = db.get(Run, id)
        if run is None:
            raise HTTPException(404, "Unknown experiment")
        return s.Metrics.model_validate(run.metadata_json)

    @app.get("/models/compare")
    def compare(
        db: DB,
        metric: Literal["log_loss", "brier"] = "log_loss",
        split: Literal["validation", "test"] = "test",
    ) -> list[s.Experiment]:
        """Best (lowest) score first."""
        return sorted(experiments(db), key=lambda e: getattr(getattr(e, split), metric))

    @app.get("/models")
    def models(p: Model, db: DB) -> s.Catalog:
        return s.Catalog(
            recommended_model=p.metrics.get("recommended_model", DEFAULT_MODEL),
            test_season=p.windows[0].season,
            constant_baseline=p.metrics["test"]["constant"],
            models=experiments(db),
        )

    @app.post("/predict")
    @app.post("/forward")
    def forward(payload: s.PredictionRequest, p: Model, db: DB) -> s.Prediction:
        """Use NBA team IDs from /teams and a date within /health windows."""
        start = perf_counter()
        result = infer(payload, p)
        row = Call(
            payload=payload.model_dump(mode="json"),
            result=result.model_dump(mode="json"),
            elapsed_ms=0,
        )
        db.add(row)
        db.flush()
        row.elapsed_ms = (perf_counter() - start) * 1000
        db.commit()
        return result

    @app.get("/history")
    def history(
        db: DB,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[s.Record]:
        rows = db.scalars(select(Call).order_by(Call.id.desc()).offset(offset).limit(limit))
        return [s.Record.model_validate(row, from_attributes=True) for row in rows]

    @app.get("/stats")
    def stats(db: DB) -> s.Stats:
        """Successful calls since last reset, handler time through first database flush."""
        times = list(db.scalars(select(Call.elapsed_ms)))
        return s.Stats(
            count=len(times),
            p50_ms=float(np.percentile(times, 50)) if times else None,
            p95_ms=float(np.percentile(times, 95)) if times else None,
        )

    app.post(
        "/token",
        responses={401: {"description": "Invalid login"}, 503: {"description": "Missing settings"}},
    )(auth.issue)

    @app.delete(
        "/history",
        status_code=204,
        dependencies=[Depends(auth.admin)],
        responses={401: {"description": "Invalid JWT"}, 403: {"description": "Admin required"}},
    )
    def clear(db: DB) -> Response:
        db.execute(delete(Call))
        db.commit()
        return Response(status_code=204)

    return app


app = create_app()
