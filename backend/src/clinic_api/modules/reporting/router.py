"""Reads clinic data to produce reports (future tasks)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/reporting", tags=["reporting"])
