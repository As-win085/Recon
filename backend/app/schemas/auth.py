from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr, field_validator, validator


class RegisterRequest(BaseModel):
    """Request body for user registration."""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password (min 8 chars)")
    full_name: Optional[str] = Field(None, max_length=200, description="Full name")

    @validator("password")
    def password_strength(cls, v):
        """Basic password validation."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class LoginRequest(BaseModel):
    """Request body for user login."""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password")


class TokenResponse(BaseModel):
    """Authentication token response."""
    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="Refresh token for obtaining new access tokens")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Access token expiry in seconds")
    user: "UserRead" = Field(..., description="Authenticated user details")


class UserRead(BaseModel):
    """Read model for user information."""
    id: str = Field(..., description="User UUID as string")
    email: str = Field(..., description="User email")
    full_name: Optional[str] = Field(None, description="Full name")
    is_active: bool = Field(..., description="Whether user account is active")
    is_superuser: bool = Field(..., description="Whether user has admin privileges")
    is_verified: bool = Field(..., description="Whether email is verified")
    organization_id: Optional[str] = Field(None, description="Primary organisation ID")

    @field_validator("id", mode="before")
    @classmethod
    def coerce_uuid_to_str(cls, v):
        return str(v) if v is not None else v

    model_config = {
        "from_attributes": True,
    }


class MeResponse(BaseModel):
    """Response for /api/auth/me endpoint."""
    id: str
    email: str
    full_name: Optional[str]
    is_active: bool
    is_superuser: bool
    is_verified: bool
    organization_id: Optional[str] = None


class SessionInfo(BaseModel):
    """Information about a user session."""
    id: str
    created_at: datetime
    expires_at: datetime
    is_revoked: bool = False

    model_config = {
        "from_attributes": True,
    }


class SessionList(BaseModel):
    """List of active sessions."""
    sessions: List[SessionInfo]


class RefreshRequest(BaseModel):
    """Request body for token refresh."""
    refresh_token: str = Field(..., description="Refresh token")


class SessionRevoke(BaseModel):
    """Request body for session revocation."""
    session_id: str = Field(..., description="Session ID to revoke")


class LogoutRequest(BaseModel):
    """Request body for logout."""
    pass