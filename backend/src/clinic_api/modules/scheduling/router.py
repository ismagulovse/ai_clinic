"""Owns appointment slots, bookings, and schedules (future tasks)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/scheduling", tags=["scheduling"])
