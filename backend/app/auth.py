from __future__ import annotations

import secrets
import time
from dataclasses import dataclass
from typing import Dict, Optional

from fastapi import HTTPException, Request, Response


@dataclass
class Session:
    token: str
    expires_at: float


class SessionStore:
    def __init__(self, ttl_seconds: int = 24 * 3600) -> None:
        self.ttl_seconds = ttl_seconds
        self._sessions: Dict[str, Session] = {}

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        self._sessions[token] = Session(token=token, expires_at=time.time() + self.ttl_seconds)
        return token

    def valid(self, token: str) -> bool:
        sess = self._sessions.get(token)
        if not sess:
            return False
        if time.time() > sess.expires_at:
            self._sessions.pop(token, None)
            return False
        return True


def require_auth(request: Request, store: SessionStore) -> str:
    token = request.cookies.get("skyolo_session")
    if not token or not store.valid(token):
        raise HTTPException(status_code=401, detail="Not logged in")
    return token


def set_session_cookie(response: Response, token: str) -> None:
    # httpOnly cookie; Caddy terminates TLS
    response.set_cookie(
        key="skyolo_session",
        value=token,
        httponly=True,
        secure=False,  # becomes effectively secure once served over https; keep False to avoid localhost pain
        samesite="lax",
        max_age=24 * 3600,
        path="/",
    )

