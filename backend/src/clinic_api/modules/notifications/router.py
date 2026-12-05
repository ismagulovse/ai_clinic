"""Owns notification jobs and delivery state (future tasks)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/notifications", tags=["notifications"])
