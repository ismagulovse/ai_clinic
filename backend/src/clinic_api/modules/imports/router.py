"""Validates imports and passes results to medical records (future tasks)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/imports", tags=["imports"])
