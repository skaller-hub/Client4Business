from datetime import datetime
from enum import Enum
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class RequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class DecisionType(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    CANCEL = "cancel"


class CreateApprovalRequest(BaseModel):
    source_type: str = Field(..., min_length=1, max_length=64)
    source_id: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    reviewer_user_ids: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class ApproveDecisionRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=5000)

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class RejectDecisionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class CancelDecisionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class ApprovalResponse(BaseModel):
    id: uuid.UUID
    workspace_id: str
    source_type: str
    source_id: str
    title: str
    description: str | None = None
    status: RequestStatus
    reviewer_user_ids: list[str]
    created_by_user_id: str
    decided_by_user_id: str | None = None
    decision: DecisionType | None = None
    created_at: datetime
    updated_at: datetime
    decided_at: datetime | None = None
    version: int

    model_config = ConfigDict(from_attributes=True, alias_generator=to_camel, populate_by_name=True)


class ApprovalListResponse(BaseModel):
    items: list[ApprovalResponse]
    count: int


class ApprovalDecisionResponse(BaseModel):
    id: uuid.UUID
    workspace_id: str
    status: RequestStatus
    decision: DecisionType | None = None
    decided_by_user_id: str | None = None
    decided_at: datetime | None = None
    reason: str | None = None
    comment: str | None = None

    model_config = ConfigDict(from_attributes=True, alias_generator=to_camel, populate_by_name=True)


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    actor_user_id: str
    action: str
    previous_status: RequestStatus | None = None
    new_status: RequestStatus
    details: dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, alias_generator=to_camel, populate_by_name=True)


class OutboxEventResponse(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    request_id: uuid.UUID
    event_type: str
    payload: dict[str, Any]
    status: str
    attempts: int
    created_at: datetime
    published_at: datetime | None = None
    last_error: str | None = None

    model_config = ConfigDict(from_attributes=True, alias_generator=to_camel, populate_by_name=True)


__all__ = [
    "ApprovalDecisionResponse",
    "ApprovalListResponse",
    "ApprovalResponse",
    "ApproveDecisionRequest",
    "AuditLogResponse",
    "CancelDecisionRequest",
    "CreateApprovalRequest",
    "DecisionType",
    "OutboxEventResponse",
    "RejectDecisionRequest",
    "RequestStatus",
]
