# app/models/request.py
from sqlalchemy import Column, String, DateTime, Enum, Text, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.core.database import Base
import uuid
from enum import Enum as PyEnum
import os

# Определяем, используем ли PostgreSQL
USE_POSTGRES = os.getenv("DATABASE_URL", "").startswith("postgresql")


class RequestStatus(PyEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class SourceType(PyEnum):
    PUBLICATION = "publication"
    SCENARIO = "scenario"
    EDIT = "edit"
    EXTERNAL = "external"


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    # Используем String для SQLite, UUID для PostgreSQL
    if USE_POSTGRES:
        id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    else:
        id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    workspace_id = Column(String(100), nullable=False, index=True)

    # Request data
    source_type = Column(Enum(SourceType), nullable=False)
    source_id = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # Reviewers
    reviewer_user_ids = Column(JSON, nullable=False, default=list)

    # Status
    status = Column(Enum(RequestStatus), nullable=False, default=RequestStatus.PENDING)

    # Decisions
    decision_comment = Column(Text, nullable=True)
    decision_by = Column(String(100), nullable=True)
    decision_at = Column(DateTime, nullable=True)

    # Audit
    created_by = Column(String(100), nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    # Idempotency
    idempotency_key = Column(String(255), nullable=True, unique=True, index=True)

    # Events
    event_published = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("idx_workspace_status", "workspace_id", "status"),
        Index("idx_workspace_created", "workspace_id", "created_at"),
    )