from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, OutboxEvent, Request, RequestStatus, DecisionType
from app.schemas.approvals import CreateApprovalRequest, ApprovalResponse, ApprovalDecisionResponse


class ApprovalService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_request(
        self,
        workspace_id: str,
        payload: CreateApprovalRequest,
        user_id: str,
        idempotency_key: str | None,
    ) -> Request:
        if idempotency_key:
            existing_request = await self.session.scalar(
                select(Request).where(
                    Request.workspace_id == workspace_id,
                    Request.idempotency_key == idempotency_key,
                )
            )
            if existing_request is not None:
                return existing_request

        request = Request(
            workspace_id=workspace_id,
            source_type=payload.source_type,
            source_id=payload.source_id,
            title=payload.title,
            description=payload.description,
            reviewer_user_ids=payload.reviewer_user_ids,
            created_by_user_id=user_id,
            status=RequestStatus.PENDING,
            idempotency_key=idempotency_key,
        )

        self.session.add(request)
        await self.session.flush()

        audit_log = AuditLog(
            workspace_id=workspace_id,
            request_id=request.id,
            actor_user_id=user_id,
            action="create",
            previous_status=None,
            new_status=RequestStatus.PENDING,
            details=self._sanitize_details(
                {
                    "source_type": payload.source_type,
                    "source_id": payload.source_id,
                    "title": payload.title,
                    "description": payload.description,
                    "reviewer_user_ids": payload.reviewer_user_ids,
                }
            ),
        )
        self.session.add(audit_log)

        outbox_event = OutboxEvent(
            request_id=request.id,
            event_type="approval_request.created",
            payload=self._sanitize_payload(
                {
                    "request_id": str(request.id),
                    "workspace_id": workspace_id,
                    "source_type": payload.source_type,
                    "source_id": payload.source_id,
                    "title": payload.title,
                    "status": RequestStatus.PENDING.value,
                }
            ),
        )
        self.session.add(outbox_event)
        return request

    async def submit_decision(
        self,
        workspace_id: str,
        request_id: uuid.UUID,
        decision: DecisionType,
        user_id: str,
        comment: str | None,
        reason: str | None,
    ) -> Request:
        request = await self.session.get(Request, request_id)
        if request is None or request.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Approval request not found")

        if request.status in {
            RequestStatus.APPROVED,
            RequestStatus.REJECTED,
            RequestStatus.CANCELLED,
        }:
            raise HTTPException(status_code=400, detail="Cannot change immutable terminal state")

        previous_status = request.status
        if decision == DecisionType.APPROVE:
            request.status = RequestStatus.APPROVED
        elif decision == DecisionType.REJECT:
            request.status = RequestStatus.REJECTED
        else:
            request.status = RequestStatus.CANCELLED

        request.decision = decision
        request.decided_by_user_id = user_id
        request.decided_at = self._utc_now()
        request.version += 1

        audit_log = AuditLog(
            workspace_id=workspace_id,
            request_id=request.id,
            actor_user_id=user_id,
            action="decision",
            previous_status=previous_status,
            new_status=request.status,
            details=self._sanitize_details(
                {
                    "decision": decision.value,
                    "comment": comment,
                    "reason": reason,
                }
            ),
        )
        self.session.add(audit_log)

        outbox_event = OutboxEvent(
            request_id=request.id,
            event_type="approval_request.decided",
            payload=self._sanitize_payload(
                {
                    "request_id": str(request.id),
                    "workspace_id": workspace_id,
                    "status": request.status.value,
                    "decision": decision.value,
                }
            ),
        )
        self.session.add(outbox_event)
        return request

    async def get_request(self, workspace_id: str, request_id: uuid.UUID) -> Request | None:
        return await self.session.scalar(
            select(Request).where(Request.workspace_id == workspace_id, Request.id == request_id)
        )

    async def list_requests(self, workspace_id: str) -> list[Request]:
        result = await self.session.scalars(
            select(Request).where(Request.workspace_id == workspace_id).order_by(Request.created_at.desc())
        )
        return list(result.all())

    def _sanitize_details(self, details: dict[str, Any] | None) -> dict[str, Any] | None:
        if not details:
            return None

        sanitized: dict[str, Any] = {}
        for key, value in details.items():
            sanitized[key] = self._sanitize_value(value)
        return sanitized

    def _sanitize_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        sanitized: dict[str, Any] = {}
        for key, value in payload.items():
            sanitized[key] = self._sanitize_value(value)
        return sanitized

    def _sanitize_value(self, value: Any) -> Any:
        if value is None:
            return None

        if isinstance(value, (str, int, float, bool)):
            return value

        if isinstance(value, (dict, list, tuple)):
            return json.loads(json.dumps(value, default=str))

        return str(value)

    def _utc_now(self) -> Any:
        from datetime import datetime, timezone

        return datetime.now(timezone.utc)


__all__ = ["ApprovalService"]
