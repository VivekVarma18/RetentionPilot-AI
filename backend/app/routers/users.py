"""API Router for RetentionPilot AI Phase 8: User Management & Role Permissions."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status

from app.routers.auth import require_role
from app.schemas.admin import (
    CreateUserRequest,
    ResetUserPasswordRequest,
    RoleCapabilityRow,
    UpdateUserRequest,
    UpdateUserStatusRequest,
    UserDetailResponse,
    UserDirectoryItem,
    UserListResponse,
)
from app.services.admin_service import CAPABILITY_MATRIX, AdminService
from app.users import User

router = APIRouter(prefix="/api/users", tags=["User Management"])


@router.get("/roles/matrix", response_model=List[RoleCapabilityRow])
def get_role_capabilities_matrix(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns canonical role capability matrix (Admin vs Retention Manager)."""
    return CAPABILITY_MATRIX


@router.get("", response_model=UserListResponse)
def list_users(
    search: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(require_role("admin")),
):
    """Lists application users cleanly without exposing password hashes (Admin only)."""
    return AdminService.list_users(
        search=search,
        role=role,
        status_filter=status_filter,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserDirectoryItem, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    admin: User = Depends(require_role("admin")),
):
    """Creates a new application user with bcrypt-hashed password (Admin only)."""
    return AdminService.create_user(payload, actor=admin)


@router.get("/{user_id}", response_model=UserDetailResponse)
def get_user_detail(
    user_id: str,
    _admin: User = Depends(require_role("admin")),
):
    """Returns detailed user metadata, assigned tasks count, and audit events (Admin only)."""
    return AdminService.get_user_detail(user_id)


@router.patch("/{user_id}", response_model=UserDirectoryItem)
def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    admin: User = Depends(require_role("admin")),
):
    """Updates user display name, email, or role with last-admin protection (Admin only)."""
    return AdminService.update_user(user_id, payload, actor=admin)


@router.patch("/{user_id}/status", response_model=UserDirectoryItem)
def update_user_status(
    user_id: str,
    payload: UpdateUserStatusRequest,
    admin: User = Depends(require_role("admin")),
):
    """Activates or deactivates a user, invalidating sessions immediately (Admin only)."""
    return AdminService.update_user_status(user_id, payload, actor=admin)


@router.post("/{user_id}/reset-password")
def reset_user_password(
    user_id: str,
    payload: ResetUserPasswordRequest,
    admin: User = Depends(require_role("admin")),
):
    """Resets a user's password via secure validation and revokes prior tokens (Admin only)."""
    return AdminService.reset_user_password(user_id, payload, actor=admin)
