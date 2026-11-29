"""
Service layer for RetentionPilot AI Phase 8: Settings, User Management, Security & Audit Logs.
Never stores or logs plaintext passwords, password hashes, JWT tokens, or secret keys.
"""
from __future__ import annotations

import json
import math
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.auth import create_access_token, hash_password, verify_password
from app.import_storage import get_import_storage
from app.schemas.admin import (
    AppSettingsPayload,
    AuditLogEntry,
    AuditLogListResponse,
    ChangeOwnPasswordRequest,
    CreateUserRequest,
    ResetUserPasswordRequest,
    RoleCapabilityRow,
    SettingsResponse,
    UpdateOwnProfileRequest,
    UpdateUserRequest,
    UpdateUserStatusRequest,
    UserDetailResponse,
    UserDirectoryItem,
    UserListResponse,
)
from app.users import User, ensure_default_users_seeded, get_user_by_id

USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,64}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

DEFAULT_SETTINGS: Dict[str, Any] = {
    "app_name": "RetentionPilot AI",
    "app_tagline": "Predict Churn. Understand Risk. Improve Retention.",
    "timezone": "UTC",
    "date_format": "YYYY-MM-DD",
    "currency_display": "USD ($)",
    "session_expire_minutes": 480,
    "min_password_length": 8,
    "require_strong_password": True,
    "max_import_file_mb": 10,
    "staged_validation_ttl_hours": 24,
    "overdue_banner_enabled": True,
}

SETTING_CATEGORIES = {
    "app_name": "general",
    "app_tagline": "general",
    "timezone": "general",
    "date_format": "general",
    "currency_display": "general",
    "session_expire_minutes": "security",
    "min_password_length": "security",
    "require_strong_password": "security",
    "max_import_file_mb": "data",
    "staged_validation_ttl_hours": "data",
    "overdue_banner_enabled": "notifications",
}

CAPABILITY_MATRIX: List[RoleCapabilityRow] = [
    RoleCapabilityRow(capability="View executive & analytics dashboards", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="View & search Customer Management directory", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="Import CSV batches (Data Import)", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="Execute Churn Prediction Center inference", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="Manage Retention Action Center tasks & logs", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="View Customer Value & CLV analytics", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="View & export PDF / CSV Reports", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="Manage users, roles, status & password resets", admin=True, retention_manager=False),
    RoleCapabilityRow(capability="Modify application-wide settings & security policy", admin=True, retention_manager=False),
    RoleCapabilityRow(capability="View Security & Administrative Audit Log", admin=True, retention_manager=False),
    RoleCapabilityRow(capability="Update own profile (name & email)", admin=True, retention_manager=True),
    RoleCapabilityRow(capability="Change own password", admin=True, retention_manager=True),
]

ALLOWED_USER_SORTS = {
    "user_id": "user_id",
    "username": "username",
    "display_name": "display_name",
    "email": "email",
    "role": "role",
    "is_active": "is_active",
    "created_at": "created_at",
    "last_login_at": "last_login_at",
}

SENSITIVE_KEY_TOKENS = ("password", "token", "secret", "hash", "credential")


def _sanitize_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
    clean: Dict[str, Any] = {}
    for k, v in (meta or {}).items():
        if any(tok in k.lower() for tok in SENSITIVE_KEY_TOKENS):
            continue
        clean[k] = v
    return clean


def _to_directory_item(u: User) -> UserDirectoryItem:
    return UserDirectoryItem(
        user_id=u.user_id,
        username=u.username,
        display_name=u.display_name,
        email=u.email,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at,
        updated_at=u.updated_at,
        last_login_at=u.last_login_at,
    )


class AdminService:
    @staticmethod
    def _ensure_settings_seeded(con) -> None:
        now = datetime.now(timezone.utc)
        for key, default_val in DEFAULT_SETTINGS.items():
            exists = con.execute("SELECT 1 FROM app_settings WHERE setting_key = ?", [key]).fetchone()
            if not exists:
                con.execute(
                    """
                    INSERT INTO app_settings (setting_key, setting_value, category, updated_at, updated_by)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [key, json.dumps(default_val), SETTING_CATEGORIES[key], now, "system"],
                )

    @classmethod
    def get_settings_dict(cls) -> Dict[str, Any]:
        storage = get_import_storage()
        con = storage.connect()
        try:
            cls._ensure_settings_seeded(con)
            rows = con.execute("SELECT setting_key, setting_value FROM app_settings").fetchall()
            out = dict(DEFAULT_SETTINGS)
            for k, v in rows:
                if k in out:
                    try:
                        out[k] = json.loads(v)
                    except Exception:
                        pass
            return out
        finally:
            con.close()

    @classmethod
    def get_session_expire_minutes(cls) -> int:
        try:
            return int(cls.get_settings_dict().get("session_expire_minutes", 480))
        except Exception:
            return 480

    @classmethod
    def get_max_import_bytes(cls) -> int:
        try:
            mb = int(cls.get_settings_dict().get("max_import_file_mb", 10))
            return max(1, min(10, mb)) * 1024 * 1024
        except Exception:
            return 10 * 1024 * 1024

    @classmethod
    def get_staged_validation_ttl_hours(cls) -> float:
        from app.config import get_staged_validation_ttl_hours

        try:
            cfg_hours = float(cls.get_settings_dict().get("staged_validation_ttl_hours", 24))
        except Exception:
            cfg_hours = 24.0
        return get_staged_validation_ttl_hours(cfg_hours)

    @classmethod
    def _validate_password_policy(cls, password: str) -> None:
        cfg = cls.get_settings_dict()
        min_len = int(cfg.get("min_password_length", 8))
        strong = bool(cfg.get("require_strong_password", True))

        if len(password) < min_len:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Password must be at least {min_len} characters long.",
            )
        if strong:
            has_upper = any(c.isupper() for c in password)
            has_lower = any(c.islower() for c in password)
            has_digit = any(c.isdigit() for c in password)
            if not (has_upper and has_lower and has_digit):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password policy requires uppercase, lowercase, and numeric characters.",
                )

    @staticmethod
    def _record_audit(
        con,
        actor_username: str,
        actor_role: str,
        action: str,
        target_type: str,
        target_id: str,
        metadata: Dict[str, Any],
    ) -> None:
        audit_id = f"AUD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        con.execute(
            """
            INSERT INTO security_audit_logs (
                audit_id, actor_username, actor_role, action, target_type, target_id, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                audit_id,
                actor_username,
                actor_role,
                action,
                target_type,
                target_id,
                json.dumps(_sanitize_metadata(metadata)),
                datetime.now(timezone.utc),
            ],
        )

    @staticmethod
    def _next_user_id(con) -> str:
        count = int(con.execute("SELECT COUNT(*) FROM app_users").fetchone()[0])
        num = count + 1
        while True:
            cand = f"USR-{num:04d}"
            exists = con.execute("SELECT 1 FROM app_users WHERE user_id = ?", [cand]).fetchone()
            if not exists:
                return cand
            num += 1

    # ── User Management (Admin-only) ──────────────────────────────────────────
    @staticmethod
    def list_users(
        search: Optional[str] = None,
        role: Optional[str] = None,
        status_filter: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "asc",
        page: int = 1,
        page_size: int = 20,
    ) -> UserListResponse:
        ensure_default_users_seeded()
        storage = get_import_storage()
        con = storage.connect()
        try:
            all_rows = con.execute(
                """
                SELECT user_id, username, display_name, email, role, is_active, created_at, updated_at, last_login_at
                FROM app_users
                """
            ).fetchall()
        finally:
            con.close()

        active_count = sum(1 for r in all_rows if bool(r[5]))
        admin_count = sum(1 for r in all_rows if r[4] == "admin")
        mgr_count = sum(1 for r in all_rows if r[4] == "retention_manager")

        items: List[UserDirectoryItem] = []
        q = search.strip().lower() if search and search.strip() else None
        r_filter = role.strip().lower() if role and role.strip().lower() != "all" else None
        s_filter = status_filter.strip().lower() if status_filter and status_filter.strip().lower() != "all" else None

        for r in all_rows:
            item = UserDirectoryItem(
                user_id=str(r[0]),
                username=str(r[1]),
                display_name=str(r[2]),
                email=str(r[3]),
                role=str(r[4]),
                is_active=bool(r[5]),
                created_at=str(r[6])[:19] if r[6] is not None else None,
                updated_at=str(r[7])[:19] if r[7] is not None else None,
                last_login_at=str(r[8])[:19] if r[8] is not None else None,
            )
            if r_filter and item.role.lower() != r_filter:
                continue
            if s_filter == "active" and not item.is_active:
                continue
            if s_filter == "inactive" and item.is_active:
                continue
            if q:
                hay = f"{item.user_id} {item.username} {item.display_name} {item.email} {item.role}".lower()
                if q not in hay:
                    continue
            items.append(item)

        field = sort_by if sort_by in ALLOWED_USER_SORTS else "created_at"
        rev = sort_order.lower() == "desc"
        items.sort(key=lambda x: str(getattr(x, field) or ""), reverse=rev)

        total = len(items)
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        safe_page = min(max(1, page), total_pages)
        start = (safe_page - 1) * page_size
        page_items = items[start : start + page_size]

        return UserListResponse(
            items=page_items,
            total=total,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
            active_count=active_count,
            admin_count=admin_count,
            retention_manager_count=mgr_count,
        )

    @classmethod
    def get_user_detail(cls, user_id: str) -> UserDetailResponse:
        ensure_default_users_seeded()
        u = get_user_by_id(user_id)
        if not u:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User '{user_id}' not found.")

        storage = get_import_storage()
        con = storage.connect()
        try:
            task_tot = int(
                con.execute("SELECT COUNT(*) FROM retention_tasks WHERE LOWER(assigned_to) = LOWER(?)", [u.username]).fetchone()[0]
            )
            task_open = int(
                con.execute(
                    "SELECT COUNT(*) FROM retention_tasks WHERE LOWER(assigned_to) = LOWER(?) AND status IN ('Pending', 'In Progress', 'Contacted')",
                    [u.username],
                ).fetchone()[0]
            )
            audit_rows = con.execute(
                """
                SELECT audit_id, actor_username, action, metadata_json, created_at
                FROM security_audit_logs
                WHERE target_id = ? OR LOWER(actor_username) = LOWER(?)
                ORDER BY created_at DESC
                LIMIT 10
                """,
                [u.user_id, u.username],
            ).fetchall()
        finally:
            con.close()

        return UserDetailResponse(
            user=_to_directory_item(u),
            capabilities=CAPABILITY_MATRIX,
            assigned_tasks_total=task_tot,
            assigned_tasks_open=task_open,
            recent_audit_events=[
                {
                    "audit_id": r[0],
                    "actor_username": r[1],
                    "action": r[2],
                    "metadata": json.loads(r[3]) if r[3] else {},
                    "created_at": str(r[4])[:19],
                }
                for r in audit_rows
            ],
        )

    @classmethod
    def create_user(cls, req: CreateUserRequest, actor: User) -> UserDirectoryItem:
        ensure_default_users_seeded()
        uname = req.username.strip().lower()
        email = req.email.strip().lower()
        dname = req.display_name.strip()

        if not USERNAME_RE.match(uname):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username must be 3-64 characters containing letters, numbers, '.', '_', or '-'.",
            )
        if not EMAIL_RE.match(email):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email address format.")
        cls._validate_password_policy(req.password)

        storage = get_import_storage()
        con = storage.connect()
        try:
            if con.execute("SELECT 1 FROM app_users WHERE LOWER(username) = LOWER(?)", [uname]).fetchone():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Username '{uname}' is already taken.")
            if con.execute("SELECT 1 FROM app_users WHERE LOWER(email) = LOWER(?)", [email]).fetchone():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Email '{email}' is already registered.")

            uid = cls._next_user_id(con)
            now = datetime.now(timezone.utc)
            con.begin()
            try:
                con.execute(
                    """
                    INSERT INTO app_users (
                        user_id, username, hashed_password, role, display_name,
                        email, is_active, token_version, created_at, updated_at, last_login_at
                    ) VALUES (?, ?, ?, ?, ?, ?, TRUE, 1, ?, ?, NULL)
                    """,
                    [uid, uname, hash_password(req.password), req.role, dname, email, now, now],
                )
                cls._record_audit(
                    con,
                    actor.username,
                    actor.role,
                    "USER_CREATED",
                    "user",
                    uid,
                    {"username": uname, "role": req.role, "email": email},
                )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        created = get_user_by_id(uid)
        assert created is not None
        return _to_directory_item(created)

    @classmethod
    def update_user(cls, user_id: str, req: UpdateUserRequest, actor: User) -> UserDirectoryItem:
        ensure_default_users_seeded()
        target = get_user_by_id(user_id)
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User '{user_id}' not found.")

        new_name = req.display_name.strip() if req.display_name is not None else target.display_name
        new_email = req.email.strip().lower() if req.email is not None else target.email
        new_role = req.role if req.role is not None else target.role

        if not EMAIL_RE.match(new_email):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email address format.")

        role_changed = new_role != target.role
        if role_changed and target.role == "admin" and new_role != "admin":
            if target.user_id == actor.user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote your own administrator account (self-lockout protection).",
                )

        storage = get_import_storage()
        con = storage.connect()
        try:
            dup_email = con.execute(
                "SELECT 1 FROM app_users WHERE LOWER(email) = LOWER(?) AND user_id != ?",
                [new_email, target.user_id],
            ).fetchone()
            if dup_email:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Email '{new_email}' is already registered.")

            if role_changed and target.role == "admin" and target.is_active and new_role != "admin":
                active_admins = int(
                    con.execute("SELECT COUNT(*) FROM app_users WHERE role = 'admin' AND is_active = TRUE").fetchone()[0]
                )
                if active_admins <= 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Cannot demote the last active system administrator.",
                    )

            now = datetime.now(timezone.utc)
            new_ver = target.token_version + 1 if role_changed else target.token_version
            con.begin()
            try:
                con.execute(
                    """
                    UPDATE app_users
                    SET display_name = ?, email = ?, role = ?, token_version = ?, updated_at = ?
                    WHERE user_id = ?
                    """,
                    [new_name, new_email, new_role, new_ver, now, target.user_id],
                )
                if role_changed:
                    cls._record_audit(
                        con,
                        actor.username,
                        actor.role,
                        "ROLE_CHANGED",
                        "user",
                        target.user_id,
                        {"username": target.username, "old_role": target.role, "new_role": new_role},
                    )
                else:
                    cls._record_audit(
                        con,
                        actor.username,
                        actor.role,
                        "USER_UPDATED",
                        "user",
                        target.user_id,
                        {"username": target.username, "display_name": new_name, "email": new_email},
                    )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        updated = get_user_by_id(target.user_id)
        assert updated is not None
        return _to_directory_item(updated)

    @classmethod
    def update_user_status(cls, user_id: str, req: UpdateUserStatusRequest, actor: User) -> UserDirectoryItem:
        ensure_default_users_seeded()
        target = get_user_by_id(user_id)
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User '{user_id}' not found.")

        if not req.is_active and target.user_id == actor.user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate your own account (self-lockout protection).",
            )

        storage = get_import_storage()
        con = storage.connect()
        try:
            if not req.is_active and target.role == "admin" and target.is_active:
                active_admins = int(
                    con.execute("SELECT COUNT(*) FROM app_users WHERE role = 'admin' AND is_active = TRUE").fetchone()[0]
                )
                if active_admins <= 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Cannot deactivate the last active system administrator.",
                    )

            now = datetime.now(timezone.utc)
            new_ver = target.token_version + 1 if not req.is_active else target.token_version
            con.begin()
            try:
                con.execute(
                    "UPDATE app_users SET is_active = ?, token_version = ?, updated_at = ? WHERE user_id = ?",
                    [bool(req.is_active), new_ver, now, target.user_id],
                )
                cls._record_audit(
                    con,
                    actor.username,
                    actor.role,
                    "USER_ACTIVATED" if req.is_active else "USER_DEACTIVATED",
                    "user",
                    target.user_id,
                    {"username": target.username, "session_tokens_revoked": not req.is_active},
                )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        updated = get_user_by_id(target.user_id)
        assert updated is not None
        return _to_directory_item(updated)

    @classmethod
    def reset_user_password(cls, user_id: str, req: ResetUserPasswordRequest, actor: User) -> Dict[str, Any]:
        ensure_default_users_seeded()
        target = get_user_by_id(user_id)
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User '{user_id}' not found.")

        if req.new_password != req.confirm_password:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password and confirmation do not match.")
        cls._validate_password_policy(req.new_password)

        storage = get_import_storage()
        con = storage.connect()
        try:
            now = datetime.now(timezone.utc)
            new_ver = target.token_version + 1
            con.begin()
            try:
                con.execute(
                    "UPDATE app_users SET hashed_password = ?, token_version = ?, updated_at = ? WHERE user_id = ?",
                    [hash_password(req.new_password), new_ver, now, target.user_id],
                )
                cls._record_audit(
                    con,
                    actor.username,
                    actor.role,
                    "PASSWORD_RESET",
                    "user",
                    target.user_id,
                    {"username": target.username, "prior_sessions_invalidated": True},
                )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        return {
            "message": f"Password reset completed for '{target.username}'. All prior active sessions have been invalidated.",
            "user_id": target.user_id,
        }

    # ── Self Profile & Password Change (Admin & Retention Manager) ────────────
    @classmethod
    def update_own_profile(cls, req: UpdateOwnProfileRequest, current_user: User) -> UserDirectoryItem:
        new_name = req.display_name.strip()
        new_email = req.email.strip().lower()
        if not EMAIL_RE.match(new_email):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email address format.")

        storage = get_import_storage()
        con = storage.connect()
        try:
            dup_email = con.execute(
                "SELECT 1 FROM app_users WHERE LOWER(email) = LOWER(?) AND user_id != ?",
                [new_email, current_user.user_id],
            ).fetchone()
            if dup_email:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Email '{new_email}' is already registered.")

            now = datetime.now(timezone.utc)
            con.begin()
            try:
                con.execute(
                    "UPDATE app_users SET display_name = ?, email = ?, updated_at = ? WHERE user_id = ?",
                    [new_name, new_email, now, current_user.user_id],
                )
                cls._record_audit(
                    con,
                    current_user.username,
                    current_user.role,
                    "SELF_PROFILE_UPDATED",
                    "user",
                    current_user.user_id,
                    {"display_name": new_name, "email": new_email},
                )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        updated = get_user_by_id(current_user.user_id)
        assert updated is not None
        return _to_directory_item(updated)

    @classmethod
    def change_own_password(cls, req: ChangeOwnPasswordRequest, current_user: User) -> Dict[str, Any]:
        if not verify_password(req.current_password, current_user.hashed_password):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
        if req.new_password != req.confirm_password:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password and confirmation do not match.")
        if req.new_password == req.current_password:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must differ from current password.")
        cls._validate_password_policy(req.new_password)

        storage = get_import_storage()
        con = storage.connect()
        try:
            now = datetime.now(timezone.utc)
            new_ver = current_user.token_version + 1
            con.begin()
            try:
                con.execute(
                    "UPDATE app_users SET hashed_password = ?, token_version = ?, updated_at = ? WHERE user_id = ?",
                    [hash_password(req.new_password), new_ver, now, current_user.user_id],
                )
                cls._record_audit(
                    con,
                    current_user.username,
                    current_user.role,
                    "SELF_PASSWORD_CHANGED",
                    "user",
                    current_user.user_id,
                    {"prior_sessions_invalidated": True},
                )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        from datetime import timedelta
        mins = cls.get_session_expire_minutes()
        new_token = create_access_token(
            {"sub": current_user.username, "role": current_user.role, "ver": new_ver},
            expires_delta=timedelta(minutes=mins),
        )
        return {
            "message": "Password changed successfully. Previous session tokens have been revoked.",
            "access_token": new_token,
            "token_type": "bearer",
        }

    # ── Application Settings & Audit Log ──────────────────────────────────────
    @classmethod
    def get_settings_response(cls, current_user: User) -> SettingsResponse:
        storage = get_import_storage()
        con = storage.connect()
        try:
            cls._ensure_settings_seeded(con)
            rows = con.execute("SELECT setting_key, setting_value, updated_at, updated_by FROM app_settings").fetchall()
        finally:
            con.close()

        raw = dict(DEFAULT_SETTINGS)
        latest_ts = None
        latest_by = None
        for k, v, ts, by in rows:
            if k in raw:
                try:
                    raw[k] = json.loads(v)
                except Exception:
                    pass
                ts_s = str(ts)[:19] if ts is not None else None
                if ts_s and (latest_ts is None or ts_s > latest_ts):
                    latest_ts = ts_s
                    latest_by = str(by)

        return SettingsResponse(
            settings=AppSettingsPayload(**raw),
            read_only_for_role=current_user.role != "admin",
            notification_channel_status=(
                "In-app overdue banners are active when Retention Action Center tasks pass due dates. "
                "External SMTP email delivery is not configured in this local deployment."
            ),
            supported_import_formats=[".csv (UTF-8, schema validated against 25 ML features + organization_id)"],
            model_policy_note=(
                "Active churn classifier gradient_boosting_initial.pkl is locked read-only; "
                "CLV 90-day regressor artifacts are isolated under backend/data/clv/."
            ),
            updated_at=latest_ts,
            updated_by=latest_by,
        )

    @classmethod
    def update_settings(cls, payload: AppSettingsPayload, actor: User) -> SettingsResponse:
        storage = get_import_storage()
        con = storage.connect()
        try:
            cls._ensure_settings_seeded(con)
            old_cfg = cls.get_settings_dict()
            new_cfg = payload.model_dump()
            if new_cfg.get("staged_validation_ttl_hours") is None:
                new_cfg["staged_validation_ttl_hours"] = int(old_cfg.get("staged_validation_ttl_hours", 24))
            now = datetime.now(timezone.utc)
            changed_keys = [k for k in DEFAULT_SETTINGS if old_cfg.get(k) != new_cfg.get(k)]

            con.begin()
            try:
                for key, val in new_cfg.items():
                    con.execute(
                        """
                        UPDATE app_settings
                        SET setting_value = ?, updated_at = ?, updated_by = ?
                        WHERE setting_key = ?
                        """,
                        [json.dumps(val), now, actor.username, key],
                    )
                cls._record_audit(
                    con,
                    actor.username,
                    actor.role,
                    "SETTINGS_UPDATED",
                    "settings",
                    "global_config",
                    {"changed_keys": changed_keys, "max_import_file_mb": payload.max_import_file_mb, "session_expire_minutes": payload.session_expire_minutes},
                )
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

        return cls.get_settings_response(actor)

    @staticmethod
    def list_audit_logs(
        action: Optional[str] = None,
        actor_search: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> AuditLogListResponse:
        storage = get_import_storage()
        con = storage.connect()
        try:
            clauses: List[str] = []
            params: List[Any] = []
            if action and action.strip().lower() != "all":
                clauses.append("action = ?")
                params.append(action.strip().upper())
            if actor_search and actor_search.strip():
                clauses.append("(LOWER(actor_username) LIKE LOWER(?) OR LOWER(target_id) LIKE LOWER(?))")
                pat = f"%{actor_search.strip()}%"
                params.extend([pat, pat])

            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            total = int(con.execute(f"SELECT COUNT(*) FROM security_audit_logs {where_sql}", params).fetchone()[0])
            total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
            safe_page = min(max(1, page), total_pages)
            offset = (safe_page - 1) * page_size

            rows = con.execute(
                f"""
                SELECT audit_id, actor_username, actor_role, action, target_type, target_id, metadata_json, created_at
                FROM security_audit_logs
                {where_sql}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            ).fetchall()
        finally:
            con.close()

        items = [
            AuditLogEntry(
                audit_id=str(r[0]),
                actor_username=str(r[1]),
                actor_role=str(r[2]),
                action=str(r[3]),
                target_type=str(r[4]),
                target_id=str(r[5]),
                metadata=json.loads(r[6]) if r[6] else {},
                created_at=str(r[7])[:19],
            )
            for r in rows
        ]
        return AuditLogListResponse(
            items=items,
            total=total,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
        )
