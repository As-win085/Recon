from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class AgentCreate(BaseModel):
    """Request body for agent registration."""
    name: str = Field(..., min_length=1, max_length=255, description="Human-readable agent name/description")
    kind: str = Field("coding", min_length=1, max_length=50, description="Type of agent (coding, analysis, automation, etc.)")
    capabilities: Optional[dict] = Field(None, description="JSON-defined agent capabilities/scopes")
    credential: str = Field(..., min_length=8, description="Agent API key or credential")


class AgentCreds(BaseModel):
    """Credential provided by agent at runtime (never stored raw)."""
    credential: str = Field(..., description="Plaintext API key/credential to hash and verify")


class AgentRead(BaseModel):
    """Read model for agent information."""
    id: str = Field(..., description="Agent UUID as string")
    name: str = Field(..., description="Agent name/description")
    kind: str = Field(..., description="Type of agent")
    is_active: bool = Field(..., description="Whether agent is active")
    last_activity_at: Optional[datetime] = Field(None, description="Last activity timestamp")
    created_at: datetime = Field(..., description="Registration timestamp")

    model_config = {
        "from_attributes": True,
    }


class AgentList(BaseModel):
    """List of agents."""
    agents: List[AgentRead] = Field(default_factory=list)


class AgentAuthenticate(BaseModel):
    """Request to authenticate an agent."""
    credential: str = Field(..., description="Agent API key/credential to verify")


class AgentAuthenticateResponse(BaseModel):
    """Response for agent authentication."""
    agent: AgentRead
    access_token: str = Field(..., description="JWT access token for agent API calls")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Access token expiry in seconds")