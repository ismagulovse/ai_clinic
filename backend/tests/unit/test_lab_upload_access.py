"""The laboratory upload is restricted to an active administrator."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from clinic_api.modules.access.authorization import (
    AccessDenied,
    ResourceRef,
    require_access,
)
from clinic_api.modules.access.sessions import Principal


def test_upload_right_refuses_patient_and_accepts_admin() -> None:
    resource = ResourceRef("import_collection", None)
    for role in ("patient", "admin"):
        db = Mock()
        db.get.return_value = SimpleNamespace(
            user_id=1, role=role, is_active=True, must_change_initial_password=False
        )
        db.scalar.return_value = SimpleNamespace(archived_at=None)
        principal = Principal(1, 1, role, False)
        if role == "admin":
            require_access(db, principal, "upload_lab_file", resource)
        else:
            with pytest.raises(AccessDenied):
                require_access(db, principal, "upload_lab_file", resource)
