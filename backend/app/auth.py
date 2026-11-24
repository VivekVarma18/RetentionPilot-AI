"""
Auth configuration and JWT utilities for RetentionPilot AI.
Uses python-jose for JWT tokens and passlib[bcrypt] for password hashing.
No production credentials are hardcoded — demo seeds only.
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
import bcrypt as _bcrypt

# ── JWT Config ────────────────────────────────────────────────────────────────
# In production, load from environment variable; default is a local dev secret.
SECRET_KEY = os.environ.get(
    "RETENTIONPILOT_SECRET_KEY",
    "retentionpilot-dev-secret-change-in-production-2026"
)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))  # 8h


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
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
