"""
Auth configuration and JWT utilities for RetentionPilot AI.
Uses python-jose for JWT tokens and bcrypt for password hashing.
In production (APP_ENV=production), RETENTIONPILOT_SECRET_KEY is mandatory
and fallback development secrets are rejected at startup and token runtime.
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
import bcrypt as _bcrypt

from app.config import get_raw_cors_origins, is_production

_DEV_FALLBACK_SECRET = "retentionpilot-dev-secret-change-in-production-2026"
MIN_PRODUCTION_SECRET_LENGTH = 32

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))  # 8h


def get_jwt_secret_key() -> str:
    """
    Returns active JWT signing secret.
    Enforces a strong environment-supplied key when APP_ENV=production.
    """
    env_secret = os.environ.get("RETENTIONPILOT_SECRET_KEY", "").strip()
    if is_production():
        if not env_secret:
            raise RuntimeError(
                "RETENTIONPILOT_SECRET_KEY environment variable is required when APP_ENV=production."
            )
        if env_secret == _DEV_FALLBACK_SECRET or len(env_secret) < MIN_PRODUCTION_SECRET_LENGTH:
            raise RuntimeError(
                f"RETENTIONPILOT_SECRET_KEY must not match the development fallback and must be at least "
                f"{MIN_PRODUCTION_SECRET_LENGTH} characters in production."
            )
        return env_secret

    return env_secret or _DEV_FALLBACK_SECRET


def validate_security_configuration() -> None:
    """
    Validates mandatory security and runtime invariants during FastAPI startup:
    - Strong RETENTIONPILOT_SECRET_KEY in production (AUD-02)
    - Explicit CORS origins without wildcard '*' in production (AUD-05)
    - Single-worker Uvicorn enforcement for DuckDB single-writer safety (AUD-07)
    """
    get_jwt_secret_key()
    if is_production():
        if "*" in get_raw_cors_origins():
            raise RuntimeError(
                "Wildcard '*' in CORS_ALLOW_ORIGINS is forbidden when APP_ENV=production."
            )
        for env_key in ("WEB_CONCURRENCY", "UVICORN_WORKERS"):
            val = os.environ.get(env_key, "").strip()
            if val and val != "1":
                raise RuntimeError(
                    f"{env_key}={val} is unsupported in production; DuckDB requires single-worker mode (--workers 1)."
                )


# Keep module constant for backward compatibility in local development;
# runtime JWT calls use get_jwt_secret_key() dynamically so env changes are respected.
SECRET_KEY = os.environ.get("RETENTIONPILOT_SECRET_KEY", _DEV_FALLBACK_SECRET)


# ── Password Hashing (bcrypt directly — avoids passlib/bcrypt 5.x incompatibility) ──
def verify_password(plain: str, hashed: str) -> bool:
    return _bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode["exp"] = expire
    return jwt.encode(to_encode, get_jwt_secret_key(), algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, get_jwt_secret_key(), algorithms=[ALGORITHM])
    except JWTError:
        return None
