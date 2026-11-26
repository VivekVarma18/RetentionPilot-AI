"""
Auth router for RetentionPilot AI.
POST /api/auth/login  — returns JWT access token (enforces session policy & token_version)
GET  /api/auth/me     — returns current user profile (requires valid active token)
"""
from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel

from app.auth import verify_password, create_access_token, decode_token
from app.security import extract_client_ip, get_login_rate_limiter
from app.services.admin_service import AdminService
from app.users import get_user, record_user_login, User

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    display_name: str
    username: str
    user_id: str


class UserProfile(BaseModel):
    user_id: str
    username: str
    display_name: str
    email: str
    role: str
    is_active: bool
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None


def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    payload = decode_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    username: Optional[str] = payload.get("sub")
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    user = get_user(username)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    # Reject revoked tokens whenever user password/role/active state changed
    token_ver = payload.get("ver")
    if token_ver is not None and int(token_ver) != int(user.token_version):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated due to account security update. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_role(*roles: str):
    """Factory for role-based route protection."""
    def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not permitted for this action.",
            )
        return current_user
    return checker


@router.post("/login", response_model=TokenResponse)
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
    """Authenticate user and return a signed JWT access token (IP rate-limited)."""
    client_ip = extract_client_ip(request)
    allowed, retry_after, _ = get_login_rate_limiter().check_and_record(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts from this IP. Please retry in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = get_user(form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

    record_user_login(user.username)
    expire_mins = AdminService.get_session_expire_minutes()
    token = create_access_token(
        {"sub": user.username, "role": user.role, "ver": user.token_version},
        expires_delta=timedelta(minutes=expire_mins),
    )
    return TokenResponse(
        access_token=token,
        role=user.role,
        display_name=user.display_name,
        username=user.username,
        user_id=user.user_id,
    )


@router.get("/me", response_model=UserProfile)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return UserProfile(
        user_id=current_user.user_id,
        username=current_user.username,
        display_name=current_user.display_name,
        email=current_user.email,
        role=current_user.role,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        last_login_at=current_user.last_login_at,
    )


@router.post("/logout")
def logout():
    """Client-side logout — instructs the client to discard the token."""
    return {"message": "Logged out. Please discard your access token."}
