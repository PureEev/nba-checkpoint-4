import os
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import JSON, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


def url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///nba.db")


class Base(DeclarativeBase):
    pass


class Call(Base):
    __tablename__ = "calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    elapsed_ms: Mapped[float]
    payload: Mapped[dict[str, object]] = mapped_column(JSON)
    result: Mapped[dict[str, object]] = mapped_column(JSON)


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(primary_key=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON)


def session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as db:
        yield db


DB = Annotated[Session, Depends(session)]
