from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime


class OrganizationCreate(BaseModel):
    """Request body for creating an organisation."""
    name: str = Field(..., min_length=1, max_length=200, description="Organisation name")
    description: Optional[str] = Field(None, max_length=500, description="Organisation description")


class OrganizationUpdate(BaseModel):
    """Request body for updating an organisation."""
    name: Optional[str] = Field(None, min_length=1, max_length=200, description="Organisation name")
    description: Optional[str] = Field(None, max_length=500, description="Organisation description")
    is_active: Optional[bool] = Field(None, description="Organisation active status")


class OrganizationRead(BaseModel):
    """Read model for organisation information."""
    id: str = Field(..., description="Organisation UUID as string")
    name: str = Field(..., description="Organisation name")
    description: Optional[str] = Field(None, description="Organisation description")
    is_active: bool = Field(..., description="Whether organisation is active")
    member_count: int = Field(..., description="Count of active members")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {
        "from_attributes": True,
    }


class OrganizationMemberRead(BaseModel):
    """Read model for organisation member - shows membership with role (audit only)."""
    id: str = Field(..., description="Membership UUID as string")
    user_id: str = Field(..., description="User UUID as string")
    role: str = Field(..., description="Role (audit tracking only: creator, admin, developer, viewer, member)")
    status: str = Field(..., description="Membership status (active, removed)")
    joined_at: datetime
    left_at: Optional[datetime] = Field(None, description="When member left, if applicable")

    model_config = {
        "from_attributes": True,
    }


class InvitationCreate(BaseModel):
    """Request body for creating an invitation."""
    email: EmailStr = Field(..., description="Invitee email address")
    role: Optional[str] = Field(None, max_length=50, description="Role to assign upon acceptance (audit tracking)")


class InvitationRead(BaseModel):
    """Read model for invitation."""
    id: str = Field(..., description="Invitation UUID as string")
    email: str = Field(..., description="Invitee email")
    role: str = Field(..., description="Role assigned upon acceptance (audit tracking)")
    expires_at: datetime
    used: bool = Field(..., description="Whether invitation has been used")
    created_at: datetime

    model_config = {
        "from_attributes": True,
    }


class InvitationAccept(BaseModel):
    """Request body for accepting an invitation."""
    token: str = Field(..., description="Invitation token")


class RuleChangeRead(BaseModel):
    """Read model for rule change audit trail."""
    id: str = Field(..., description="Rule change UUID as string")
    rule_id: str = Field(..., description="Rule that was changed")
    changed_by: str = Field(..., description="User who changed the rule")
    changes: dict = Field(..., description="JSON diff of what changed")
    summary: Optional[str] = Field(None, description="Human-readable summary")
    changed_at: datetime

    model_config = {
        "from_attributes": True,
    }