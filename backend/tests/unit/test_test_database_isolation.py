import pytest
from pydantic import ValidationError

from clinic_api.settings import TestSettings as IntegrationSettings


@pytest.mark.parametrize(
    ("ordinary", "test"),
    [
        (
            "mysql+pymysql://work:one@localhost:3306/clinic_test",
            "mysql+pymysql://check:two@127.0.0.1/clinic_test",
        ),
        (
            "mysql+pymysql://work:one@localhost/clinic_test?charset=utf8mb4",
            "mysql+pymysql://check:two@localhost:3306/clinic_test",
        ),
    ],
)
def test_same_database_is_rejected_even_if_credentials_or_options_differ(
    ordinary: str, test: str
) -> None:
    with pytest.raises(ValidationError, match="separate database"):
        IntegrationSettings(database_url=ordinary, test_database_url=test)


def test_distinct_test_database_is_allowed() -> None:
    settings = IntegrationSettings(
        database_url="mysql+pymysql://work:one@localhost/clinic",
        test_database_url="mysql+pymysql://check:two@localhost/clinic_test",
    )
    assert settings.test_database_url.get_secret_value().endswith("/clinic_test")
