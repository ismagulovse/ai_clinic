"""Clinic calendar day used for registration validation."""

from datetime import date, datetime
from zoneinfo import ZoneInfo


def clinic_today(zone: str, now: datetime | None = None) -> date:
    current = now or datetime.now(ZoneInfo(zone))
    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return current.astimezone(ZoneInfo(zone)).date()
