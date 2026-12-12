"""Seed immutable educational reference data before starting HTTP."""

from sqlalchemy import create_engine

from clinic_api.modules.access.consents.seed import seed_consents
from clinic_api.modules.scheduling.catalog import seed_services
from clinic_api.settings import Settings


def main() -> None:
    engine = create_engine(Settings().database_url.get_secret_value())
    try:
        with engine.begin() as connection:
            seed_consents(connection)
            seed_services(connection)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
