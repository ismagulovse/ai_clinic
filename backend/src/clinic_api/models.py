"""Import all domain tables before Alembic reads shared metadata."""

from clinic_api.database import Base
from clinic_api.modules.access import models as access_models  # noqa: F401
from clinic_api.modules.imports import models as import_models  # noqa: F401
from clinic_api.modules.medical_records import models as medical_models  # noqa: F401
from clinic_api.modules.notifications import models as notification_models  # noqa: F401
from clinic_api.modules.scheduling import models as scheduling_models  # noqa: F401

__all__ = ["Base"]
