from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from clinic_api.modules.scheduling.policy_verification import (
    EducationalFormatVerifier,
    InvalidPolicyCheckResult,
    PolicyCheckRequest,
    PolicyCheckResult,
    PolicyNotFoundOrMismatch,
    refresh_policy_check,
)

NOW = datetime(2026, 12, 12, 8, 0)
REQUEST = PolicyCheckRequest(7, "oms", "00123")


def test_educational_format_has_no_network_and_never_confirms_insurance():
    adapter = EducationalFormatVerifier()
    result = adapter.verify(REQUEST, NOW)
    assert result == PolicyCheckResult("unknown", NOW, "educational-format-v1")
    invalid = adapter.verify(PolicyCheckRequest(7, "oms", "ABC"), NOW)
    assert invalid.status == "error"
    assert invalid.reason == "invalid_policy_number"


def test_replaceable_adapter_four_states_and_safe_errors_without_commit():
    policy = SimpleNamespace(
        policy_id=7,
        policy_type="oms",
        policy_number="00123",
        check_status="unknown",
        checked_at=None,
        check_source=None,
    )
    db = Mock()
    db.scalar.return_value = policy

    class Adapter:
        source = "test-adapter"

        def __init__(self, status):
            self.status = status

        def verify(self, request, now):
            reason = "test_error" if self.status == "error" else None
            return PolicyCheckResult(self.status, now, self.source, reason)

    for status in ("unknown", "active", "inactive", "error"):
        result = refresh_policy_check(db, REQUEST, Adapter(status), NOW)
        assert result.status == policy.check_status == status
        assert policy.checked_at == NOW
        assert policy.check_source == "test-adapter"
    db.commit.assert_not_called()
    db.flush.assert_not_called()

    class Failing(Adapter):
        def verify(self, request, now):
            raise RuntimeError("internal secret")

    result = refresh_policy_check(db, REQUEST, Failing("active"), NOW)
    assert result.status == policy.check_status == "error"
    assert result.reason == "adapter_unavailable"
    assert "internal secret" not in repr(result)

    class Bad(Adapter):
        def verify(self, request, now):
            return PolicyCheckResult("error", now, self.source, None)

    previous = policy.check_status
    with pytest.raises(InvalidPolicyCheckResult):
        refresh_policy_check(db, REQUEST, Bad("error"), NOW)
    assert policy.check_status == previous

    db.scalar.return_value = None
    with pytest.raises(PolicyNotFoundOrMismatch):
        refresh_policy_check(db, REQUEST, Adapter("active"), NOW)
    db.scalar.return_value = policy
    with pytest.raises(PolicyNotFoundOrMismatch):
        refresh_policy_check(
            db, PolicyCheckRequest(7, "oms", "999"), Adapter("active"), NOW
        )
    assert policy.check_status == previous

    class Aware(Adapter):
        def verify(self, request, now):
            return PolicyCheckResult("active", datetime.now(timezone.utc), self.source)

    with pytest.raises(InvalidPolicyCheckResult):
        refresh_policy_check(db, REQUEST, Aware("active"), NOW)
