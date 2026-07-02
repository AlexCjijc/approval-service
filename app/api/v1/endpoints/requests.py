# app/api/v1/endpoints/requests.py
from fastapi import APIRouter, Depends, HTTPException, status, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.core.database import get_db
from app.core.auth import get_auth_context, require_permission, AuthContext
from app.services.request_service import RequestService
from app.schemas.request import (
    CreateApprovalRequest, ApproveRequest, RejectRequest, CancelRequest,
    ApprovalRequestResponse, ListRequestsResponse
)
from app.core.events import EventPublisher

router = APIRouter()


@router.post(
    "/workspaces/{workspace_id}/approval-requests",
    response_model=ApprovalRequestResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_approval_request(
        workspace_id: str = Path(..., description="Workspace ID"),
        data: CreateApprovalRequest = None,
        auth: AuthContext = Depends(require_permission("approval:create")),
        db: AsyncSession = Depends(get_db)
):
    """
    Create a new approval request.
    """
    if workspace_id != auth.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )

    service = RequestService(db, EventPublisher())
    result = await service.create_request(
        workspace_id=workspace_id,
        user_id=auth.user_id,
        data=data,
        idempotency_key=data.idempotency_key
    )
    return result


@router.get(
    "/workspaces/{workspace_id}/approval-requests",
    response_model=ListRequestsResponse
)
async def list_approval_requests(
        workspace_id: str = Path(..., description="Workspace ID"),
        status: Optional[str] = Query(None, description="Filter by status"),
        limit: int = Query(100, ge=1, le=1000, description="Number of results"),
        offset: int = Query(0, ge=0, description="Pagination offset"),
        auth: AuthContext = Depends(require_permission("approval:read")),
        db: AsyncSession = Depends(get_db)
):
    """
    List approval requests in a workspace.
    """
    if workspace_id != auth.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )

    service = RequestService(db)
    return await service.list_requests(
        workspace_id=workspace_id,
        user_id=auth.user_id,
        status=status,
        limit=limit,
        offset=offset
    )


@router.get(
    "/workspaces/{workspace_id}/approval-requests/{request_id}",
    response_model=ApprovalRequestResponse
)
async def get_approval_request(
        workspace_id: str = Path(..., description="Workspace ID"),
        request_id: str = Path(..., description="Request ID"),
        auth: AuthContext = Depends(require_permission("approval:read")),
        db: AsyncSession = Depends(get_db)
):
    """
    Get a specific approval request.
    """
    if workspace_id != auth.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )

    service = RequestService(db)
    return await service.get_request(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id
    )


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/approve",
    response_model=ApprovalRequestResponse
)
async def approve_approval_request(
        workspace_id: str = Path(..., description="Workspace ID"),
        request_id: str = Path(..., description="Request ID"),
        data: ApproveRequest = None,
        auth: AuthContext = Depends(require_permission("approval:decide")),
        db: AsyncSession = Depends(get_db)
):
    """
    Approve a pending approval request.
    """
    if workspace_id != auth.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )

    service = RequestService(db, EventPublisher())
    return await service.approve_request(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        data=data
    )


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/reject",
    response_model=ApprovalRequestResponse
)
async def reject_approval_request(
        workspace_id: str = Path(..., description="Workspace ID"),
        request_id: str = Path(..., description="Request ID"),
        data: RejectRequest = None,
        auth: AuthContext = Depends(require_permission("approval:decide")),
        db: AsyncSession = Depends(get_db)
):
    """
    Reject a pending approval request.
    """
    if workspace_id != auth.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )

    service = RequestService(db, EventPublisher())
    return await service.reject_request(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        data=data
    )


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/cancel",
    response_model=ApprovalRequestResponse
)
async def cancel_approval_request(
        workspace_id: str = Path(..., description="Workspace ID"),
        request_id: str = Path(..., description="Request ID"),
        data: CancelRequest = None,
        auth: AuthContext = Depends(require_permission("approval:cancel")),
        db: AsyncSession = Depends(get_db)
):
    """
    Cancel a pending approval request.
    """
    if workspace_id != auth.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )

    service = RequestService(db, EventPublisher())
    return await service.cancel_request(
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        data=data
    )