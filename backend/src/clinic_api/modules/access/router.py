"""Owns identity, consent, authentication, and authorization (future tasks)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/access", tags=["access"])
