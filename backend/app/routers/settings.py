"""API Router for RetentionPilot AI Phase 8: Settings, Profile & Security Audit Log."""
from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.routers.auth import require_role
from app.schemas.admin import (
    AppSettingsPayload,
    AuditLogListResponse,
    ChangeOwnPasswordRequest,
    SettingsResponse,
    UpdateOwnProfileRequest,
    UserDirectoryItem,
)
from app.services.admin_service import AdminService
from app.users import User

router = APIRouter(prefix="/api/settings", tags=["Settings & Security"])


@router.get("", response_model=SettingsResponse)
def get_application_settings(
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns persisted application settings (editable by Admin, read-only policy for Retention Manager)."""
    return AdminService.get_settings_response(current_user)


@router.put("", response_model=SettingsResponse)
def update_application_settings(
    payload: AppSettingsPayload,
    admin: User = Depends(require_role("admin")),
):
    """Updates functional general, security, data, and notification settings (Admin only)."""
    return AdminService.update_settings(payload, actor=admin)


@router.patch("/profile", response_model=UserDirectoryItem)
def update_own_profile(
    payload: UpdateOwnProfileRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Allows any authenticated user to update their own display name and email."""
    return AdminService.update_own_profile(payload, current_user)


@router.post("/profile/password")
def change_own_password(
    payload: ChangeOwnPasswordRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Allows any authenticated user to change their own password with current-password verification."""
    return AdminService.change_own_password(payload, current_user)


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_security_audit_logs(
    action: Optional[str] = Query(None),
    actor: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    _admin: User = Depends(require_role("admin")),
):
    """Lists chronological non-sensitive administrative audit events (Admin only)."""
    return AdminService.list_audit_logs(
        action=action,
        actor_search=actor,
        page=page,
        page_size=page_size,
    )
