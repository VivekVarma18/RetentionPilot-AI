"""
In-memory user store for RetentionPilot AI.
Production deployments should replace this with a database table.
Passwords are bcrypt-hashed — never stored in plain text.
"""
from dataclasses import dataclass, field
from typing import Optional, List
from app.auth import hash_password

ROLES = ["admin", "retention_manager"]


@dataclass
class User:
    username: str
    hashed_password: str
    role: str          # "admin" | "retention_manager"
    display_name: str
    email: str
    is_active: bool = True


# ── Demo users (hashed at startup — no plain-text passwords at rest) ──────────
# Change these credentials or load from environment before any external deployment.
_DEMO_USERS: List[User] = [
    User(
        username="admin",
        hashed_password=hash_password("RetentionAdmin2026!"),
        role="admin",
        display_name="System Administrator",
        email="admin@retentionpilot.local",
    ),
    User(
        username="retention.manager",
        hashed_password=hash_password("RetentionMgr2026!"),
        role="retention_manager",
        display_name="Retention Manager",
        email="manager@retentionpilot.local",
    ),
]

_USER_DB: dict[str, User] = {u.username: u for u in _DEMO_USERS}


def get_user(username: str) -> Optional[User]:
    return _USER_DB.get(username)


def get_all_users() -> List[User]:
    return list(_USER_DB.values())
