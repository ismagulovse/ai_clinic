import pytest
from pydantic import ValidationError

from clinic_api.modules.access.staff_schemas import StaffInput, StaffView


def test_staff_roles_and_safe_projection():
    doctor = StaffInput(
        login=" doctor ",
        initial_password="secret",
        full_name=" Dr ",
        position=" Physician ",
        role="doctor",
        specialty=" Surgery ",
    )
    admin = StaffInput(
        login="admin",
        initial_password="secret",
        full_name="Admin",
        position="Manager",
        role="admin",
    )
    assert (doctor.login, doctor.full_name, doctor.specialty) == (
        "doctor",
        "Dr",
        "Surgery",
    )
    assert admin.specialty is None
    output = StaffView(
        user_id=1,
        login=doctor.login,
        role=doctor.role,
        is_active=True,
        full_name=doctor.full_name,
        position=doctor.position,
        specialty=doctor.specialty,
    )
    assert "password" not in str(output.model_dump())


def test_staff_rejects_bad_fields_and_role():
    valid = dict(
        login="staff",
        initial_password="secret",
        full_name="Name",
        position="Position",
        role="doctor",
        specialty="Surgery",
    )
    for changes in (
        {"role": "patient"},
        {"login": " "},
        {"full_name": " "},
        {"position": " "},
        {"specialty": " "},
        {"specialty": None},
        {"role": "admin", "specialty": "Surgery"},
        {"initial_password": ""},
    ):
        with pytest.raises(ValidationError):
            StaffInput(**(valid | changes))
