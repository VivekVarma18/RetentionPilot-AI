"""
Persistent DuckDB-backed user repository for RetentionPilot AI (Phase 8).
Replaces in-memory dict while preserving the exact User interface, ROLES,
get_user(), and get_all_users() signatures used across Phases 1-7.
Passwords are bcrypt-hashed — never stored or returned in plain text.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

from app.auth import hash_password
from app.import_storage import get_import_storage

ROLES = ["admin", "retention_manager"]

_SEED_LOCK = threading.RLock()
_INITIALIZED = False


@dataclass
class User:
    username: str
    hashed_password: str
    role: str          # "admin" | "retention_manager"
    display_name: str
    email: str
    is_active: bool = True
    user_id: str = ""
    token_version: int = 1
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    last_login_at: Optional[str] = None


def _row_to_user(row) -> User:
    return User(
        user_id=str(row[0]),
        username=str(row[1]),
        hashed_password=str(row[2]),
        role=str(row[3]),
        display_name=str(row[4]),
        email=str(row[5]),
        is_active=bool(row[6]),
        token_version=int(row[7]),
        created_at=str(row[8])[:19] if row[8] is not None else None,
        updated_at=str(row[9])[:19] if row[9] is not None else None,
        last_login_at=str(row[10])[:19] if row[10] is not None else None,
    )


def ensure_default_users_seeded() -> None:
    """Seeds canonical demo users into app_users ONLY if missing (never overwrites existing edits)."""
    storage = get_import_storage()
    with _SEED_LOCK:
        con = storage.connect()
        try:
            now = datetime.now(timezone.utc)
            defaults = [
                (
                    "USR-0001",
                    "admin",
                    "RetentionAdmin2026!",
                    "admin",
                    "System Administrator",
                    "admin@retentionpilot.local",
                ),
                (
                    "USR-0002",
                    "retention.manager",
                    "RetentionMgr2026!",
                    "retention_manager",
                    "Retention Manager",
                    "manager@retentionpilot.local",
                ),
            ]
            for uid, uname, raw_pw, role, dname, email in defaults:
                exists = con.execute(
                    "SELECT 1 FROM app_users WHERE LOWER(username) = LOWER(?)",
                    [uname],
                ).fetchone()
                if not exists:
                    con.execute(
                        """
                        INSERT INTO app_users (
                            user_id, username, hashed_password, role, display_name,
                            email, is_active, token_version, created_at, updated_at, last_login_at
                        ) VALUES (?, ?, ?, ?, ?, ?, TRUE, 1, ?, ?, NULL)
                        """,
                        [uid, uname, hash_password(raw_pw), role, dname, email, now, now],
                    )
        finally:
            con.close()


_SELECT_COLS = """
    user_id, username, hashed_password, role, display_name,
    email, is_active, token_version, created_at, updated_at, last_login_at
"""

# Backward-compatible test hook (Phases 3-5 inject ephemeral roles cleanly)
_USER_DB: dict[str, User] = {}


def get_user(username: str) -> Optional[User]:
    uname = username.strip()
    if uname in _USER_DB:
        return _USER_DB[uname]
    ensure_default_users_seeded()
    storage = get_import_storage()
    con = storage.connect()
    try:
        row = con.execute(
            f"SELECT {_SELECT_COLS} FROM app_users WHERE LOWER(username) = LOWER(?)",
            [uname],
        ).fetchone()
        return _row_to_user(row) if row else None
    finally:
        con.close()


def get_user_by_id(user_id: str) -> Optional[User]:
    ensure_default_users_seeded()
    storage = get_import_storage()
    con = storage.connect()
    try:
        row = con.execute(
            f"SELECT {_SELECT_COLS} FROM app_users WHERE user_id = ?",
            [user_id.strip()],
        ).fetchone()
        return _row_to_user(row) if row else None
    finally:
        con.close()


def get_all_users() -> List[User]:
    ensure_default_users_seeded()
    storage = get_import_storage()
    con = storage.connect()
    try:
        rows = con.execute(
            f"SELECT {_SELECT_COLS} FROM app_users ORDER BY created_at ASC, user_id ASC"
        ).fetchall()
        return [_row_to_user(r) for r in rows]
    finally:
        con.close()


def record_user_login(username: str) -> None:
    ensure_default_users_seeded()
    storage = get_import_storage()
    con = storage.connect()
    try:
        con.execute(
            "UPDATE app_users SET last_login_at = ? WHERE LOWER(username) = LOWER(?)",
            [datetime.now(timezone.utc), username.strip()],
        )
    finally:
        con.close()
