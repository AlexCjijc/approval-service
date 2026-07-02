# app/api/v1/__init__.py
from fastapi import APIRouter
from app.api.v1.endpoints import requests

router = APIRouter()
router.include_router(requests.router, tags=["approval-requests"])