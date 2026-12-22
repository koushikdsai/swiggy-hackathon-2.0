"""Authentication & OTP helpers (dev-mode mock SMS/email OTP backed by Redis 5-min TTL)."""
from __future__ import annotations

import secrets
from typing import Any
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import User
from app.db.postgres import get_db
from app.db.redis_store import redis_store

OTP_TTL_SECONDS = 300      # 5 minutes
SESSION_TTL_SECONDS = 86400 * 7
RATE_LIMIT_MAX_OTP = 10
RATE_LIMIT_WINDOW = 600


def _generate_otp() -> str:
    return f"{secrets.randbelow(9000) + 1000}"


def issue_otp(target: str, purpose: str = "login") -> dict[str, Any]:
    settings = get_settings()
    rl_key = f"rl:otp:{purpose}:{target}"
    hits = redis_store.incr_with_ttl(rl_key, RATE_LIMIT_WINDOW)
    if hits > RATE_LIMIT_MAX_OTP:
        raise HTTPException(status_code=429, detail="Too many OTP requests. Please wait a few minutes.")

    code = "4829" if settings.demo_mode and target.endswith("9876543210") else _generate_otp()
    redis_store.set_ex(f"otp:{purpose}:{target}", code, OTP_TTL_SECONDS)
    payload: dict[str, Any] = {
        "target": target,
        "purpose": purpose,
        "expires_in_seconds": OTP_TTL_SECONDS,
        "message": "Mock OTP issued (dev mode — no SMS/email sent)",
    }
    if settings.dev_show_otp:
        payload["dev_otp"] = code
    return payload


def verify_otp_code(target: str, code: str, purpose: str = "login") -> bool:
    key = f"otp:{purpose}:{target}"
    expected = redis_store.get(key)
    if not expected:
        return False
    if expected != code.strip():
        return False
    redis_store.delete(key)
    return True


def create_session(user: User) -> str:
    token = f"cmp_{secrets.token_urlsafe(24)}"
    redis_store.set_ex(f"sess:{token}", user.id, SESSION_TTL_SECONDS)
    return token


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer session token")
    token = authorization.split(" ", 1)[1].strip()
    user_id = redis_store.get(f"sess:{token}")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def require_role(*allowed_roles: str):
    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Role '{user.role}' cannot access this endpoint (requires {', '.join(allowed_roles)})",
            )
        return user
    return _guard
