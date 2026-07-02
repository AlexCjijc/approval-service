# app/schemas/request.py
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict
import uuid


class SourceType(str, Enum):
    PUBLICATION = "publication"
    SCENARIO = "scenario"
    EDIT = "edit"
    EXTERNAL = "external"


class RequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


# Request schemas
class CreateApprovalRequest(BaseModel):
    source_type: SourceType
    source_id: str = Field(..., max_length=100)
    title: str = Field(..., max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    reviewer_user_ids: List[str] = Field(default_factory=list)
    idempotency_key: Optional[str] = Field(None, max_length=255)

    @validator('reviewer_user_ids')
    def validate_reviewers(cls, v):
        if len(v) > 50:
            raise ValueError("Too many reviewers (max 50)")
        return list(set(v))  # Remove duplicates


class ApproveRequest(BaseModel):
    comment: Optional[str] = Field(None, max_length=1000)


class RejectRequest(BaseModel):
    reason: str = Field(..., max_length=1000)


class CancelRequest(BaseModel):
    reason: str = Field(..., max_length=1000)


# Response schemas
class ApprovalRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # Добавить эту строку

    id: str
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    description: Optional[str]
    reviewer_user_ids: List[str]
    status: RequestStatus
    decision_comment: Optional[str]
    decision_by: Optional[str]
    decision_at: Optional[datetime]
    created_by: str
    created_at: datetime
    updated_at: datetime


class ListRequestsResponse(BaseModel):
    requests: List[ApprovalRequestResponse]
    total: int
    limit: int
    offset: int