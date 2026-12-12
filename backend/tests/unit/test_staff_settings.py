"""Focused validation checks for TASK-006-CORE."""

import pytest
from pydantic import ValidationError

from clinic_api.modules.access.staff_schemas import StaffSettingsInput


def test_doctor_settings_deduplicate_codes_without_losing_order() -> None:
    data = StaffSettingsInput(
        role="doctor",
        full_name="  Врач  ",
        position="Врач",
        specialty="Терапевт",
        service_codes=[" CONSULT ", "LAB", "CONSULT"],
    )
    assert data.full_name == "Врач"
    assert data.service_codes == ["CONSULT", "LAB"]


def test_admin_cannot_assign_services_and_doctor_requires_specialty() -> None:
    with pytest.raises(ValidationError):
        StaffSettingsInput(
            role="admin", full_name="Админ", position="Админ", service_codes=["CONSULT"]
        )
    with pytest.raises(ValidationError):
        StaffSettingsInput(
            role="doctor", full_name="Врач", position="Врач", service_codes=[]
        )
