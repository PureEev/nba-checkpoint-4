import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, SecretStr


class Credentials(BaseModel):
    username: str
    password: SecretStr


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


def key() -> str:
    value = os.getenv("JWT_SECRET", "")
    if len(value.encode()) < 32:
        raise HTTPException(503, "JWT_SECRET must be at least 32 bytes")
    return value


def issue(body: Credentials) -> Token:
    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        raise HTTPException(503, "Admin login disabled")
    if body.username != "admin" or not secrets.compare_digest(
        body.password.get_secret_value().encode(), password.encode()
    ):
        raise HTTPException(401, "Invalid credentials")
    return Token(
        access_token=jwt.encode(
            {"sub": "admin", "exp": datetime.now(UTC) + timedelta(minutes=30)},
            key(),
            algorithm="HS256",
        )
    )


def admin(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
) -> None:
    if credentials:
        try:
            claims = jwt.decode(
                credentials.credentials,
                key(),
                algorithms=["HS256"],
                options={"require": ["sub", "exp"]},
            )
        except jwt.InvalidTokenError:
            pass
        else:
            if claims["sub"] != "admin":
                raise HTTPException(403, "Admin required")
            return
    raise HTTPException(401, "Valid bearer token required", headers={"WWW-Authenticate": "Bearer"})
