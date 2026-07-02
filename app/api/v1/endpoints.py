from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthContext, verify_workspace_and_permissions
from app.db.models import DecisionType as DbDecisionType
from app.db.session import get_async_session
from app.schemas.approvals import (
    ApprovalDecisionResponse,
    ApprovalListResponse,
    ApprovalResponse,
    ApproveDecisionRequest,
    CancelDecisionRequest,
    CreateApprovalRequest,
    RejectDecisionRequest,
)
from app.services.approval import ApprovalService


router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/approval-requests", tags=["approval-requests"])


get_session = get_async_session


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ApprovalResponse)
async def create_approval_request(
    workspace_id: Annotated[str, Path(...)],
    payload: CreateApprovalRequest,
    auth_context: Annotated[AuthContext, Depends(verify_workspace_and_permissions("approval:create"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    session: AsyncSession = Depends(get_session),
) -> ApprovalResponse:
    service = ApprovalService(session)
    request = await service.create_request(
        workspace_id=workspace_id,
        payload=payload,
        user_id=auth_context.user_id,
        idempotency_key=idempotency_key,
    )
    return ApprovalResponse.model_validate(request)


@router.get("", response_model=ApprovalListResponse)
async def list_approval_requests(
    workspace_id: Annotated[str, Path(...)],
    auth_context: Annotated[AuthContext, Depends(verify_workspace_and_permissions("approval.read"))],
    session: AsyncSession = Depends(get_session),
) -> ApprovalListResponse:
    service = ApprovalService(session)
    requests = await service.list_requests(workspace_id=workspace_id)
    return ApprovalListResponse(
        items=[ApprovalResponse.model_validate(item) for item in requests],
        count=len(requests),
    )


@router.get("/{request_id}", response_model=ApprovalResponse)
async def get_approval_request(
    workspace_id: Annotated[str, Path(...)],
    request_id: Annotated[uuid.UUID, Path(...)],
    auth_context: Annotated[AuthContext, Depends(verify_workspace_and_permissions("approval.read"))],
    session: AsyncSession = Depends(get_session),
) -> ApprovalResponse:
    service = ApprovalService(session)
    request = await service.get_request(workspace_id=workspace_id, request_id=request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return ApprovalResponse.model_validate(request)


@router.post("/{request_id}/approve", response_model=ApprovalDecisionResponse)
async def approve_approval_request(
    workspace_id: Annotated[str, Path(...)],
    request_id: Annotated[uuid.UUID, Path(...)],
    payload: ApproveDecisionRequest,
    auth_context: Annotated[AuthContext, Depends(verify_workspace_and_permissions("approval:decide"))],
    session: AsyncSession = Depends(get_session),
) -> ApprovalDecisionResponse:
    service = ApprovalService(session)
    request = await service.submit_decision(
        workspace_id=workspace_id,
        request_id=request_id,
        decision=DbDecisionType.APPROVE,
        user_id=auth_context.user_id,
        comment=payload.comment,
        reason=None,
    )
    return ApprovalDecisionResponse.model_validate(request)


@router.post("/{request_id}/reject", response_model=ApprovalDecisionResponse)
async def reject_approval_request(
    workspace_id: Annotated[str, Path(...)],
    request_id: Annotated[uuid.UUID, Path(...)],
    payload: RejectDecisionRequest,
    auth_context: Annotated[AuthContext, Depends(verify_workspace_and_permissions("approval:decide"))],
    session: AsyncSession = Depends(get_session),
) -> ApprovalDecisionResponse:
    service = ApprovalService(session)
    request = await service.submit_decision(
        workspace_id=workspace_id,
        request_id=request_id,
        decision=DbDecisionType.REJECT,
        user_id=auth_context.user_id,
        comment=None,
        reason=payload.reason,
    )
    return ApprovalDecisionResponse.model_validate(request)


@router.post("/{request_id}/cancel", response_model=ApprovalDecisionResponse)
async def cancel_approval_request(
    workspace_id: Annotated[str, Path(...)],
    request_id: Annotated[uuid.UUID, Path(...)],
    payload: CancelDecisionRequest,
    auth_context: Annotated[AuthContext, Depends(verify_workspace_and_permissions("approval:cancel"))],
    session: AsyncSession = Depends(get_session),
) -> ApprovalDecisionResponse:
    service = ApprovalService(session)
    request = await service.submit_decision(
        workspace_id=workspace_id,
        request_id=request_id,
        decision=DbDecisionType.CANCEL,
        user_id=auth_context.user_id,
        comment=None,
        reason=payload.reason,
    )
    return ApprovalDecisionResponse.model_validate(request)


__all__ = ["router"]
