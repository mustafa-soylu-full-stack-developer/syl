"""Standard-library password and session utilities for SYL applications."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Iterable


PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < 8 or len(password) > 256:
        raise ValueError("Password must contain 8–256 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        if iterations < 100_000:
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            iterations,
        )
        return hmac.compare_digest(expected, actual)
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class Session:
    token: str
    user_id: str
    expires_at: float
    csrf_token: str


class SessionStore:
    def __init__(self, lifetime_seconds: int = 60 * 60 * 8):
        self.lifetime_seconds = lifetime_seconds
        self._sessions: dict[str, Session] = {}
        self._lock = threading.RLock()

    def create(self, user_id: str) -> Session:
        now = time.time()
        session = Session(
            token=secrets.token_urlsafe(32),
            user_id=user_id,
            expires_at=now + self.lifetime_seconds,
            csrf_token=secrets.token_urlsafe(32),
        )
        with self._lock:
            self._sessions[session.token] = session
        return session

    def get(self, token: str | None) -> Session | None:
        if not token:
            return None
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None
            if session.expires_at <= time.time():
                self._sessions.pop(token, None)
                return None
            return session

    def delete(self, token: str | None) -> None:
        if token:
            with self._lock:
                self._sessions.pop(token, None)

    def delete_for_user(self, user_id: str) -> None:
        with self._lock:
            for token, session in list(self._sessions.items()):
                if session.user_id == user_id:
                    self._sessions.pop(token, None)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()

    def verify_csrf(self, session: Session, supplied: str | None) -> bool:
        return bool(supplied) and hmac.compare_digest(session.csrf_token, supplied)
