"""Pydantic schemas for RetentionPilot AI Phase 8: Settings & User Management."""
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

RoleType = Literal["admin", "retention_manager"]


class UserDirectoryItem(BaseModel):
    user_id: str
    username: str
    display_name: str
    email: str
    role: str
    is_active: bool
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    last_login_at: Optional[str] = None


class UserListResponse(BaseModel):
    items: List[UserDirectoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    active_count: int
    admin_count: int
    retention_manager_count: int


class RoleCapabilityRow(BaseModel):
    capability: str
    admin: bool
    retention_manager: bool
    enforced_on_backend: bool = True


class UserDetailResponse(BaseModel):
    user: UserDirectoryItem
    capabilities: List[RoleCapabilityRow]
    assigned_tasks_total: int
    assigned_tasks_open: int
    recent_audit_events: List[Dict[str, Any]]


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    display_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=120)
    role: RoleType
    password: str = Field(..., min_length=6, max_length=128)


class UpdateUserRequest(BaseModel):
    display_name: Optional[str] = Field(None, min_length=2, max_length=100)
    email: Optional[str] = Field(None, min_length=5, max_length=120)
    role: Optional[RoleType] = None


class UpdateUserStatusRequest(BaseModel):
    is_active: bool


class ResetUserPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_password: str = Field(..., min_length=6, max_length=128)


class UpdateOwnProfileRequest(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=120)


class ChangeOwnPasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_password: str = Field(..., min_length=6, max_length=128)


class AppSettingsPayload(BaseModel):
    app_name: str = Field(..., min_length=2, max_length=80)
    app_tagline: str = Field(..., min_length=2, max_length=140)
    timezone: str = Field(..., min_length=2, max_length=64)
    date_format: Literal["YYYY-MM-DD", "DD-MMM-YYYY", "MM/DD/YYYY"]
    currency_display: Literal["USD ($)", "EUR (€)", "INR (₹)"]
    session_expire_minutes: int = Field(..., ge=15, le=1440)
    min_password_length: int = Field(..., ge=8, le=64)
    require_strong_password: bool
    max_import_file_mb: int = Field(..., ge=1, le=10)
    staged_validation_ttl_hours: Optional[int] = Field(None, ge=1, le=720)
    overdue_banner_enabled: bool


class SettingsResponse(BaseModel):
    settings: AppSettingsPayload
    read_only_for_role: bool
    notification_channel_status: str
    supported_import_formats: List[str]
    model_policy_note: str
    updated_at: Optional[str] = None
    updated_by: Optional[str] = None


class AuditLogEntry(BaseModel):
    audit_id: str
    actor_username: str
    actor_role: str
    action: str
    target_type: str
    target_id: str
    metadata: Dict[str, Any]
    created_at: str


class AuditLogListResponse(BaseModel):
    items: List[AuditLogEntry]
    total: int
    page: int
    page_size: int
    total_pages: int
