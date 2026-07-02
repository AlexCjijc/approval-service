# app/services/request_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging
import json
import uuid

from app.models.request import ApprovalRequest, RequestStatus, SourceType
from app.schemas.request import (
    CreateApprovalRequest, ApproveRequest, RejectRequest, CancelRequest,
    ApprovalRequestResponse, ListRequestsResponse
)
from app.core.events import EventPublisher

logger = logging.getLogger(__name__)


class RequestService:
    def __init__(self, db: AsyncSession, event_publisher: Optional[EventPublisher] = None):
        self.db = db
        self.event_publisher = event_publisher or EventPublisher()

    async def create_request(
            self,
            workspace_id: str,
            user_id: str,
            data: CreateApprovalRequest,
            idempotency_key: Optional[str] = None
    ) -> ApprovalRequestResponse:
        """Create a new approval request with idempotency support."""

        # Check for idempotency
        if data.idempotency_key:
            existing = await self._find_by_idempotency(workspace_id, data.idempotency_key)
            if existing:
                logger.info(f"Idempotent request: returning existing request {existing.id}")
                return self._to_response(existing)

        # Create new request
        request = ApprovalRequest(
            workspace_id=workspace_id,
            source_type=SourceType(data.source_type.value),
            source_id=data.source_id,
            title=data.title,
            description=data.description,
            reviewer_user_ids=data.reviewer_user_ids,
            created_by=user_id,
            idempotency_key=data.idempotency_key
        )

        self.db.add(request)

        try:
            await self.db.commit()
            await self.db.refresh(request)
        except IntegrityError as e:
            await self.db.rollback()
            if "idempotency_key" in str(e):
                # Concurrent request, try to find the existing one
                if data.idempotency_key:
                    existing = await self._find_by_idempotency(workspace_id, data.idempotency_key)
                    if existing:
                        return self._to_response(existing)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Request conflict"
            )

        # Publish event
        await self.event_publisher.publish(
            "approval.request.created",
            {
                "request_id": str(request.id),
                "workspace_id": request.workspace_id,
                "source_type": request.source_type.value,
                "source_id": request.source_id,
                "created_by": request.created_by,
                "reviewers": request.reviewer_user_ids
            }
        )

        logger.info(f"Created approval request {request.id} in workspace {workspace_id}")
        return self._to_response(request)

    async def get_request(
            self,
            workspace_id: str,
            request_id: str,
            user_id: str
    ) -> ApprovalRequestResponse:
        """Get a single approval request."""
        request = await self._get_by_id(workspace_id, request_id)
        return self._to_response(request)

    async def list_requests(
            self,
            workspace_id: str,
            user_id: str,
            status: Optional[str] = None,
            limit: int = 100,
            offset: int = 0
    ) -> ListRequestsResponse:
        """List approval requests in a workspace."""
        query = select(ApprovalRequest).where(
            ApprovalRequest.workspace_id == workspace_id
        )

        count_query = select(func.count()).where(
            ApprovalRequest.workspace_id == workspace_id
        )

        if status:
            try:
                status_enum = RequestStatus(status)
                query = query.where(ApprovalRequest.status == status_enum)
                count_query = count_query.where(ApprovalRequest.status == status_enum)
            except ValueError:
                pass

        query = query.order_by(ApprovalRequest.created_at.desc()).limit(limit).offset(offset)

        result = await self.db.execute(query)
        requests = result.scalars().all()

        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        return ListRequestsResponse(
            requests=[self._to_response(r) for r in requests],
            total=total,
            limit=limit,
            offset=offset
        )

    async def approve_request(
            self,
            workspace_id: str,
            request_id: str,
            user_id: str,
            data: ApproveRequest
    ) -> ApprovalRequestResponse:
        """Approve a request."""
        request = await self._get_by_id(workspace_id, request_id)

        if request.status != RequestStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot approve request with status {request.status.value}"
            )

        request.status = RequestStatus.APPROVED
        request.decision_comment = data.comment
        request.decision_by = user_id
        request.decision_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(request)

        # Publish event
        await self.event_publisher.publish(
            "approval.request.approved",
            {
                "request_id": str(request.id),
                "workspace_id": request.workspace_id,
                "decision_by": user_id,
                "comment": data.comment
            }
        )

        logger.info(f"Approved request {request_id} by {user_id}")
        return self._to_response(request)

    async def reject_request(
            self,
            workspace_id: str,
            request_id: str,
            user_id: str,
            data: RejectRequest
    ) -> ApprovalRequestResponse:
        """Reject a request."""
        request = await self._get_by_id(workspace_id, request_id)

        if request.status != RequestStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot reject request with status {request.status.value}"
            )

        request.status = RequestStatus.REJECTED
        request.decision_comment = data.reason
        request.decision_by = user_id
        request.decision_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(request)

        # Publish event
        await self.event_publisher.publish(
            "approval.request.rejected",
            {
                "request_id": str(request.id),
                "workspace_id": request.workspace_id,
                "decision_by": user_id,
                "reason": data.reason
            }
        )

        logger.info(f"Rejected request {request_id} by {user_id}")
        return self._to_response(request)

    async def cancel_request(
            self,
            workspace_id: str,
            request_id: str,
            user_id: str,
            data: CancelRequest
    ) -> ApprovalRequestResponse:
        """Cancel a request."""
        request = await self._get_by_id(workspace_id, request_id)

        if request.status != RequestStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot cancel request with status {request.status.value}"
            )

        request.status = RequestStatus.CANCELLED
        request.decision_comment = data.reason
        request.decision_by = user_id
        request.decision_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(request)

        # Publish event
        await self.event_publisher.publish(
            "approval.request.cancelled",
            {
                "request_id": str(request.id),
                "workspace_id": request.workspace_id,
                "decision_by": user_id,
                "reason": data.reason
            }
        )

        logger.info(f"Cancelled request {request_id} by {user_id}")
        return self._to_response(request)

    async def _get_by_id(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        """Get request by ID with workspace validation."""
        # Try to convert to UUID if using PostgreSQL, otherwise keep as string
        try:
            # For SQLite, we use string IDs
            if not hasattr(ApprovalRequest.id, 'python_type') or str(
                    ApprovalRequest.id.python_type) != "<class 'uuid.UUID'>":
                # SQLite mode - keep as string
                pass
            else:
                # PostgreSQL mode - validate UUID
                request_uuid = uuid.UUID(request_id)
        except ValueError:
            # If conversion fails, treat as string (SQLite mode)
            pass

        query = select(ApprovalRequest).where(
            and_(
                ApprovalRequest.id == request_id,
                ApprovalRequest.workspace_id == workspace_id
            )
        )

        result = await self.db.execute(query)
        request = result.scalar_one_or_none()

        if not request:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Request not found"
            )

        return request

    async def _find_by_idempotency(self, workspace_id: str, idempotency_key: str):
        """Find request by idempotency key."""
        query = select(ApprovalRequest).where(
            and_(
                ApprovalRequest.workspace_id == workspace_id,
                ApprovalRequest.idempotency_key == idempotency_key
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    def _to_response(self, request: ApprovalRequest) -> ApprovalRequestResponse:
        """Convert model to response schema."""
        return ApprovalRequestResponse.model_validate(request)