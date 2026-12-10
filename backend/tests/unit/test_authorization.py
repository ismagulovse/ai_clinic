"""Public guard boundary and fail-closed behavior."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import OperationalError

from clinic_api.modules.access.authorization import (
    AccessDenied,
    ResourceRef,
    StorageUnavailable,
    require_access,
)
from clinic_api.modules.access.sessions import Principal

PRINCIPAL = Principal(1, 1, "doctor", False)


@pytest.mark.parametrize(
    ("action", "resource"),
    [
        ("read_card", ResourceRef("visit", 1)),
        ("read_document", ResourceRef("patient", 1)),
        ("manage_staff", ResourceRef("staff_collection", 1)),
        ("read_card", ResourceRef("patient", None)),
        ("read_card", ResourceRef("patient", -1)),
        ("manage_schedule", ResourceRef("schedule_collection", 1)),
    ],
)
def test_invalid_pair_or_resource_denied_without_database(action, resource):
    db = Mock()
    with pytest.raises(AccessDenied) as caught:
        require_access(db, PRINCIPAL, action, resource)
    assert caught.value.code == "forbidden"
    db.assert_not_called()


def test_missing_principal_denied():
    with pytest.raises(AccessDenied):
        require_access(Mock(), None, "read_card", ResourceRef("patient", 1))


def test_database_error_is_not_authorization_success():
    db = Mock()
    db.get.side_effect = OperationalError("SELECT", {}, Exception("offline"))
    with pytest.raises(StorageUnavailable):
        require_access(db, PRINCIPAL, "read_card", ResourceRef("patient", 1))


@pytest.mark.parametrize("role", ["patient", "doctor", "admin"])
def test_collection_requires_current_admin_role_and_profile(role):
    db = Mock()
    db.get.return_value = SimpleNamespace(
        user_id=1, role=role, is_active=True, must_change_initial_password=False
    )
    db.scalar.return_value = SimpleNamespace(archived_at=None)
    principal = Principal(1, 1, role, False)
    resource = ResourceRef("staff_collection", None)
    if role == "admin":
        require_access(db, principal, "manage_staff", resource)
    else:
        with pytest.raises(AccessDenied) as caught:
            require_access(db, principal, "manage_staff", resource)
        assert caught.value.code == "forbidden"


@pytest.mark.parametrize("change", ["inactive", "restricted", "role", "profile"])
def test_changed_account_or_missing_profile_denied(change):
    db = Mock()
    db.get.return_value = SimpleNamespace(
        user_id=1,
        role="admin" if change == "role" else "doctor",
        is_active=change != "inactive",
        must_change_initial_password=change == "restricted",
    )
    db.scalar.return_value = (
        None if change == "profile" else SimpleNamespace(doctor_id=1, archived_at=None)
    )
    with pytest.raises(AccessDenied) as caught:
        require_access(db, PRINCIPAL, "read_card", ResourceRef("patient", 1))
    assert caught.value.code == "forbidden"


@pytest.mark.parametrize("role", ["patient", "doctor", "admin"])
def test_admin_card_permission_is_admin_only(role):
    db = Mock()
    db.get.return_value = SimpleNamespace(
        user_id=1, role=role, is_active=True, must_change_initial_password=False
    )
    db.scalar.return_value = SimpleNamespace(archived_at=None)
    principal = Principal(1, 1, role, False)
    resource = ResourceRef("admin_card_collection", None)
    if role == "admin":
        require_access(db, principal, "admin_read_card", resource)
    else:
        with pytest.raises(AccessDenied) as caught:
            require_access(db, principal, "admin_read_card", resource)
        assert caught.value.code == "forbidden"


@pytest.mark.parametrize("role", ["patient", "doctor"])
def test_admin_card_patient_resource_denies_non_admin(role):
    db = Mock()
    db.get.side_effect = [
        SimpleNamespace(
            user_id=1, role=role, is_active=True, must_change_initial_password=False
        ),
        SimpleNamespace(patient_id=7),
    ]
    db.scalar.return_value = SimpleNamespace(archived_at=None)
    with pytest.raises(AccessDenied) as caught:
        require_access(
            db,
            Principal(1, 1, role, False),
            "admin_read_card",
            ResourceRef("patient", 7),
        )
    assert caught.value.code == "forbidden"


def doctor_db(*, linked=None, visit=(8, 4, "completed")):
    db = Mock()
    db.get.return_value = SimpleNamespace(
        user_id=1, role="doctor", is_active=True, must_change_initial_password=False
    )
    db.scalar.side_effect = [SimpleNamespace(doctor_id=4, archived_at=None), linked]
    db.execute.return_value.one_or_none.return_value = visit
    return db


def test_another_active_booking_keeps_history_readable():
    db = doctor_db(linked=17)
    require_access(db, PRINCIPAL, "read_visit", ResourceRef("visit", 10))


def test_closed_visit_cannot_be_written_despite_another_active_booking():
    db = doctor_db(linked=17)
    with pytest.raises(AccessDenied) as caught:
        require_access(db, PRINCIPAL, "write_diagnosis", ResourceRef("visit", 10))
    assert caught.value.code == "not_found"


def test_other_doctor_visit_cannot_be_written():
    db = doctor_db(visit=(8, 5, "booked"))
    with pytest.raises(AccessDenied) as caught:
        require_access(db, PRINCIPAL, "issue_document", ResourceRef("visit", 10))
    assert caught.value.code == "not_found"


def test_unlinked_doctor_cannot_read_patient_history():
    db = doctor_db()
    with pytest.raises(AccessDenied) as caught:
        require_access(db, PRINCIPAL, "read_visit", ResourceRef("visit", 10))
    assert caught.value.code == "not_found"
