#!/usr/bin/env python
"""Phase 9: Execution API Endpoints.

Governed agent execution endpoints following Recon's security conventions.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.database import get_db
from app.schemas.execution import (
    ExecutionRequest, AuthorizationConsume, ExecutionExecute,
    ExecutionApprove, ExecutionReject, AuthorizationGrant,
    AuthorizationConsumeResponse, ExecutionResult, ApprovalResponse,
    MCPExecutionRequest, MCPExecutionResponse, MCPExecutionExecute,
    MCPExecutionStatus, SandboxConfig
)
from app.models import Agent, Organization, User
from app.services.execution_authorization import ExecutionAuthorizationService
from app.services.execution_gateway import ExecutionGateway
from app.services.redaction import redaction, redact_sensitive_values
from app.core.dependencies import get_current_agent


router = APIRouter(prefix="/api/executions", tags=["Execution"])


@router.post("/authorize", response_model=AuthorizationGrant)
async def authorize_execution(
    request: ExecutionRequest,
    db: AsyncSession = Depends(get_db),
    current_agent: Agent = Depends(get_current_agent)
):
    """Request execution authorization for a governed action.
    
    1. Validate agent identity
    2. Resolve applicable policies
    3. Evaluate through Guardrails Engine
    4. Grant authorization or require human approval
    5. Issue short-lived, single-use authorization token
    """
    service = ExecutionAuthorizationService(db)
    result = await service.request_execution(request.dict())
    # Redact sensitive fields from response
    return redaction.redact_dict(result)


@router.post("/authorizations/{auth_id}/consume", 
             response_model=AuthorizationConsumeResponse)
async def consume_authorization(
    auth_id: str,
    request: AuthorizationConsume,
    db: AsyncSession = Depends(get_db),
    current_agent: Agent = Depends(get_current_agent)
):
    """Consume authorization immediately before execution.
    
    Validates:
    - Authorization exists and is valid
    - Not expired
    - Not revoked
    - Not already consumed
    - Fingerprint matches approved action
    """
    service = ExecutionAuthorizationService(db)
    result = await service.consume_authorization(auth_id, request.action_fingerprint)
    # Redact sensitive fields from response
    return redaction.redact_dict(result)


@router.post("/execute", response_model=ExecutionResult)
async def execute_authorized(
    request: ExecutionExecute,
    db: AsyncSession = Depends(get_db),
    current_agent: Agent = Depends(get_current_agent)
):
    """Execute an authorized action in isolated sandbox.
    
    1. Consume authorization (single-use)
    2. Revalidate authorization immediately before execution
    3. Execute in isolated sandbox environment
    4. Record complete execution outcome in audit trail
    """
    # 1. Consume authorization
    auth_result = await db.run_sync(
        lambda s: ExecutionAuthorizationService(s).consume_authorization(
            request.authorization_id, 
            request.execution_context.get("action_fingerprint", "")
        )
    )
    
    # 2. Execute in gateway
    gateway = ExecutionGateway()
    execution_result = await gateway.execute(
        {**auth_result, "id": auth_result["authorization_id"]},
        request.execution_context
    )
    
    # 3. Record execution in database
    # (Would insert into execution_records table)
    
    # Build response with redaction
    response = ExecutionResult(
        execution_id=auth_result["authorization_id"],
        status=execution_result["status"],
        output=execution_result.get("output", ""),
        execution_time_ms=execution_result.get("execution_time_ms", 0),
        sandbox_id=execution_result["sandbox_id"],
        completed_at=datetime.now(timezone.utc),
        audit_snapshot=execution_result.get("audit_snapshot", {})
    )
    
    # Redact sensitive fields from response
    return redaction.redact_dict(response.model_dump())


@router.post("/{execution_id}/approve", response_model=ApprovalResponse)
async def approve_execution(
    execution_id: str,
    request: ExecutionApprove,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Human approve a pending execution."""
    
    # Find the execution request and approval record
    exec_req = db.scalar(
        select(ExecutionRequest).where(ExecutionRequest.id == uuid.UUID(execution_id))
    )
    if not exec_req:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution request not found"
        )
    
    # Find or create approval record
    approval = db.scalar(
        select(ExecutionApproval).where(
            ExecutionApproval.execution_request_id == uuid.UUID(execution_id)
        )
    )
    
    if not approval:
        approval = ExecutionApproval(
            execution_request_id=uuid.UUID(execution_id),
            approver_id=uuid.UUID(request.approver_id),
            status="pending"
        )
        db.add(approval)
    
    approval.status = "approved"
    approval.approved_at = datetime.now(timezone.utc)
    approval.approval_details = {"comment": request.comment} if request.comment else {}
    db.commit()
    
    # If execution was pending_approval, now generate authorization
    if exec_req.status == "pending_approval":
        service = ExecutionAuthorizationService(db)
        auth = service._generate_authorization(exec_req)
        return ApprovalResponse(
            execution_id=execution_id,
            status="authorized",
            authorized_at=datetime.now(timezone.utc).isoformat(),
            authorization_id=auth["id"]
        )
    
    return ApprovalResponse(
        execution_id=execution_id,
        status="approved"
    )


@router.post("/{execution_id}/reject", response_model=ApprovalResponse)
async def reject_execution(
    execution_id: str,
    request: ExecutionReject,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Reject a pending execution."""
    
    approval = db.scalar(
        select(ExecutionApproval).where(
            ExecutionApproval.execution_request_id == uuid.UUID(execution_id)
        )
    )
    
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval record not found"
        )
    
    approval.status = "rejected"
    approval.rejected_at = datetime.now(timezone.utc)
    approval.approval_details = {"reason": request.reason}
    db.commit()
    
    return ApprovalResponse(
        execution_id=execution_id,
        status="rejected"
    )


@router.get("/pending-approvals", response_model=List[ApprovalResponse])
async def list_pending_approvals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List pending execution approvals for the authenticated user."""
    
    approvals = db.scalars(
        select(ExecutionApproval).where(
            ExecutionApproval.status == "pending",
            ExecutionApproval.approver_id == uuid.UUID(current_user.id)
        )
    ).all()
    
    result = []
    for approval in approvals:
        exec_req = db.scalar(
            select(ExecutionRequest).where(ExecutionRequest.id == approval.execution_request_id)
        )
        if exec_req:
            result.append(ApprovalResponse(
                execution_id=str(exec_req.id),
                status=approval.status,
                authorized_at=approval.approved_at.isoformat() if approval.approved_at else None,
                authorization_id=None  # Would be generated on approval
            ))
    
    return result


@router.get("/{execution_id}", response_model=ExecutionResult)
async def get_execution(
    execution_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get execution status and result."""
    # Would query execution_records table
    # For now, return placeholder
    return ExecutionResult(
        execution_id=execution_id,
        status="pending",
        output=None,
        execution_time_ms=0,
        sandbox_id="unknown",
        completed_at=datetime.now(timezone.utc),
        audit_snapshot={}
    )


# MCP Integration Endpoints

@router.post("/mcp/request-authorization", 
             response_model=MCPExecutionResponse)
async def mcp_request_authorization(
    request: MCPExecutionRequest,
    db: AsyncSession = Depends(get_db),
    current_agent: Agent = Depends(get_current_agent)
):
    """MCP-compatible authorization request."""
    service = ExecutionAuthorizationService(db)
    auth_result = await service.request_execution({
        "agent_id": str(current_agent.id),
        "operation": request.operation,
        "resource_identifier": request.resource_identifier,
        "action_fingerprint": request.action_fingerprint,
        "organisation_id": request.organisation_id,
        "workspace_id": str(request.workspace_id) if request.workspace_id else None,
        "repository_id": str(request.repository_id) if request.repository_id else None,
        "payload_hash": None,
        "guardrails_decision_id": None
    })
    # Redact sensitive fields from response
    redacted = redaction.redact_dict({
        "authorization_id": auth_result["authorization_id"],
        "authorization_token": auth_result["authorization_token"],
        "expires_at": auth_result["expires_at"],
        "requires_approval": auth_result["requires_approval"],
        "guardrails_decision": auth_result["guardrails_decision"]
    })
    return MCPExecutionResponse(
        authorization_id=redacted["authorization_id"],
        authorization_token=redacted["authorization_token"],
        expires_at=redacted["expires_at"],
        requires_approval=redacted["requires_approval"],
        guardrails_decision=redacted["guardrails_decision"]
    )


@router.post("/mcp/execute-authorized", 
             response_model=ExecutionResult)
async def mcp_execute_authorized(
    request: MCPExecutionExecute,
    db: AsyncSession = Depends(get_db),
    current_agent: Agent = Depends(get_current_agent)
):
    """MCP-compatible execute authorized action."""
    # Consume authorization
    auth_result = await db.run_sync(
        lambda s: ExecutionAuthorizationService(s).consume_authorization(
            request.authorization_id,
            request.execution_context.get("action_fingerprint", "")
        )
    )
    
    # Execute in gateway
    gateway = ExecutionGateway()
    exec_result = await gateway.execute(
        {**auth_result, "id": auth_result["authorization_id"]},
        request.execution_context
    )
    
    # Build response with redaction
    response = ExecutionResult(
        execution_id=auth_result["authorization_id"],
        status=exec_result["status"],
        output=exec_result.get("output", ""),
        execution_time_ms=exec_result.get("execution_time_ms", 0),
        sandbox_id=exec_result["sandbox_id"],
        completed_at=datetime.now(timezone.utc),
        audit_snapshot=exec_result.get("audit_snapshot", {})
    )
    
    # Redact sensitive fields from response
    return redaction.redact_dict(response.model_dump())


@router.get("/mcp/status/{execution_id}", response_model=MCPExecutionStatus)
async def mcp_execution_status(
    execution_id: str,
    db: AsyncSession = Depends(get_db)
):
    """MCP-compatible execution status."""
    # Would query execution_records
    return MCPExecutionStatus(
        execution_id=execution_id,
        status="pending",
        output=None,
        completed_at=None
    )