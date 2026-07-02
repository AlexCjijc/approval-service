# app/core/auth.py
from fastapi import HTTPException, Request, Depends
from typing import List, Optional
from pydantic import BaseModel
import uuid
import logging

logger = logging.getLogger(__name__)


class AuthContext(BaseModel):
    workspace_id: str
    user_id: str
    permissions: List[str]


async def get_auth_context(request: Request) -> AuthContext:
    """
    Extract authentication context from request.
    For local development, uses mock auth headers.
    """
    # In production, this would validate JWT tokens, etc.
    # For local testing, we use headers or default values

    workspace_id = request.headers.get("X-Workspace-Id")
    user_id = request.headers.get("X-User-Id")
    permissions = request.headers.get("X-Permissions", "")

    # For local development with default values
    if not workspace_id:
        workspace_id = "workspace_default"
        logger.warning("No X-Workspace-Id header, using default")

    if not user_id:
        user_id = "user_default"
        logger.warning("No X-User-Id header, using default")

    if permissions:
        permissions_list = [p.strip() for p in permissions.split(",")]
    else:
        permissions_list = ["approval:read", "approval:create", "approval:decide", "approval:cancel"]
        logger.warning("No X-Permissions header, using default all permissions")

    return AuthContext(
        workspace_id=workspace_id,
        user_id=user_id,
        permissions=permissions_list
    )


def require_permission(permission: str):
    """Dependency factory for permission checking."""

    async def checker(auth: AuthContext = Depends(get_auth_context)):
        if permission not in auth.permissions:
            raise HTTPException(
                status_code=403,
                detail=f"Missing required permission: {permission}"
            )
        return auth

    return checker