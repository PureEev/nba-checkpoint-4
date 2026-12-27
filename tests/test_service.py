import secrets
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import create_app


def test_service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    password = secrets.token_hex()
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("ADMIN_PASSWORD", password)
    url = f"sqlite:///{tmp_path}/test.db"
    with TestClient(create_app(database_url=url)) as c:
        assert len(c.get("/info").json()["models"]) == 4
        assert c.get("/health").status_code == 200
        assert c.get("/openapi.json").json()["paths"]["/history"]["delete"]["security"]
        assert c.post("/forward", json={}).status_code == 422
        assert c.get("/experiments/missing/metrics").status_code == 404
        assert len(c.get("/experiments").json()) == 4
        rows = c.get("/models/compare?metric=brier").json()
        scores = [r["test"]["brier"] for r in rows]
        assert scores == sorted(scores)
        assert c.get("/experiments/logistic/metrics").status_code == 200
        assert c.get("/stats").json()["count"] == 0
        payload = {
            "home_team_id": "1610612760",
            "away_team_id": "1610612745",
            "game_date": "2025-10-21",
        }
        result = c.post("/forward", json=payload)
        assert result.status_code == 200
        assert 0 < result.json()["home_win_probability"] < 1
    with TestClient(create_app(database_url=url)) as c:
        assert c.get("/history").json()[0]["result"] == result.json()
        assert c.get("/stats").json()["p95_ms"] > 0
        assert c.delete("/history").status_code == 401
        assert c.delete("/history", headers={"Authorization": "Bearer invalid"}).status_code == 401
        assert c.post("/token", json={"username": "admin", "password": "wrong"}).status_code == 401
        token = c.post("/token", json={"username": "admin", "password": password}).json()[
            "access_token"
        ]
        assert c.delete("/history", headers={"Authorization": f"Bearer {token}"}).status_code == 204
        assert c.get("/history").json() == []


@pytest.mark.parametrize(
    "model", ["logistic", "random_forest", "gradient_boosting", "nearest_neighbors"]
)
def test_model_selection(tmp_path: Path, model: str) -> None:
    with TestClient(create_app(database_url=f"sqlite:///{tmp_path}/models.db")) as c:
        data = {
            "home_team_id": "1610612760",
            "away_team_id": "1610612745",
            "game_date": "2025-11-12",
            "model_id": model,
        }
        result = c.post("/forward", json=data).json()
        assert result["model_id"] == model
        assert result["stats_through"] < data["game_date"]
        assert result["home_win_probability"] + result["away_win_probability"] == pytest.approx(1)
        assert (
            c.post("/forward", json=data | {"away_team_id": data["home_team_id"]}).status_code
            == 422
        )
        assert c.get("/stats").json()["count"] == 1
