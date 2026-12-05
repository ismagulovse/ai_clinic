"""Owns visits, clinical records, and documents (future tasks)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/medical-records", tags=["medical-records"])
