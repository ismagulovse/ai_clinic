"""Replaceable, local policy checks owned by scheduling."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.scheduling.models import InsurancePolicy
from clinic_api.modules.scheduling.policies import InvalidPolicy, normalize_policy

PolicyState = Literal["unknown", "active", "inactive", "error"]
_STATES = frozenset({"unknown", "active", "inactive", "error"})


@dataclass(frozen=True)
class PolicyCheckRequest:
    policy_id: int
    policy_type: Literal["oms", "dms"]
    policy_number: str


@dataclass(frozen=True)
class PolicyCheckResult:
    status: PolicyState
    checked_at: datetime
    source: str
    reason: str | None = None


class PolicyVerifier(Protocol):
    source: str

    def verify(
        self, request: PolicyCheckRequest, now: datetime
    ) -> PolicyCheckResult: ...


class PolicyNotFoundOrMismatch(Exception):
    """The requested policy is unavailable without disclosing its owner."""


class InvalidPolicyCheckResult(Exception):
    """The configured adapter returned an unsafe or malformed result."""


class EducationalFormatVerifier:
    source = "educational-format-v1"

    def verify(self, request: PolicyCheckRequest, now: datetime) -> PolicyCheckResult:
        try:
            normalize_policy(request.policy_type, request.policy_number, "educational")
        except InvalidPolicy:
            return PolicyCheckResult("error", now, self.source, "invalid_policy_number")
        return PolicyCheckResult("unknown", now, self.source)


def _validate(result: PolicyCheckResult, verifier: PolicyVerifier) -> None:
    if not isinstance(result, PolicyCheckResult):
        raise InvalidPolicyCheckResult()
    if result.status not in _STATES:
        raise InvalidPolicyCheckResult()
    if not isinstance(result.checked_at, datetime) or result.checked_at.tzinfo:
        raise InvalidPolicyCheckResult()
    if (
        not isinstance(result.source, str)
        or not result.source.strip()
        or len(result.source) > 120
        or result.source != verifier.source
    ):
        raise InvalidPolicyCheckResult()
    if result.status == "error":
        if not isinstance(result.reason, str) or not result.reason.strip():
            raise InvalidPolicyCheckResult()
    elif result.reason is not None:
        raise InvalidPolicyCheckResult()


def refresh_policy_check(
    db: Session,
    request: PolicyCheckRequest,
    verifier: PolicyVerifier,
    now: datetime,
) -> PolicyCheckResult:
    """Update only the current policy fields inside the caller's transaction."""
    policy = db.scalar(
        select(InsurancePolicy)
        .where(InsurancePolicy.policy_id == request.policy_id)
        .with_for_update()
    )
    if (
        policy is None
        or policy.policy_type != request.policy_type
        or policy.policy_number != request.policy_number
    ):
        raise PolicyNotFoundOrMismatch()
    try:
        result = verifier.verify(request, now)
    except Exception:
        result = PolicyCheckResult("error", now, verifier.source, "adapter_unavailable")
    _validate(result, verifier)
    policy.check_status = result.status
    policy.checked_at = result.checked_at
    policy.check_source = result.source
    return result
