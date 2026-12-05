"""Validation and CLI safety without a live database."""

from unittest.mock import Mock

import pytest

from clinic_api import bootstrap_admin_cli as cli
from clinic_api.modules.access.bootstrap_admin import (
    BootstrapAdminInput,
    BootstrapError,
)


@pytest.mark.parametrize(
    "field,value",
    [
        ("login", " \t "),
        ("full_name", "\n"),
        ("position", " "),
        ("password", "\t"),
        ("login", "x" * 192),
        ("full_name", "x" * 256),
        ("position", "x" * 121),
    ],
)
def test_invalid_fields_are_rejected_without_secret(field, value):
    values = dict(
        login="admin", full_name="Test Person", position="Manager", password="secret"
    )
    values[field] = value
    with pytest.raises(BootstrapError) as error:
        BootstrapAdminInput(**values).validated()
    assert "secret" not in str(error.value)


def test_validation_trims_public_fields_but_preserves_password():
    data = BootstrapAdminInput(" admin ", " Test Person ", " Manager ", " pass ")
    assert data.validated() == BootstrapAdminInput(
        "admin", "Test Person", "Manager", " pass "
    )


def test_cli_refuses_noninteractive_and_arguments(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["bootstrap_admin_cli", "secret"])
    assert cli.main() == 2
    assert "secret" not in capsys.readouterr().out
    monkeypatch.setattr(cli.sys, "argv", ["bootstrap_admin_cli"])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: False)
    assert cli.main() == 2


def test_cli_uses_hidden_password_and_never_prints_credentials(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["bootstrap_admin_cli"])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli.sys.stderr, "isatty", lambda: True)
    answers = iter(["sample-admin", "Sample Person", "Manager"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: "private-password")
    settings = Mock()
    settings.database_url.get_secret_value.return_value = "mysql+pymysql://private-dsn"
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    engine = Mock()
    monkeypatch.setattr(cli, "make_engine", lambda url: engine)
    captured = []
    monkeypatch.setattr(cli, "bootstrap_first_admin", lambda e, d: captured.append(d))
    assert cli.main() == 0
    assert captured == [
        BootstrapAdminInput(
            "sample-admin", "Sample Person", "Manager", "private-password"
        )
    ]
    output = capsys.readouterr()
    for secret in ("sample-admin", "private-password", "private-dsn"):
        assert secret not in output.out + output.err
    engine.dispose.assert_called_once()


def test_cli_hides_driver_error(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["bootstrap_admin_cli"])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli.sys.stderr, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "field")
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: "private-password")
    monkeypatch.setattr(
        cli, "Settings", lambda: (_ for _ in ()).throw(ValueError("private-dsn"))
    )
    assert cli.main() == 1
    output = capsys.readouterr()
    assert "private-password" not in output.out + output.err
    assert "private-dsn" not in output.out + output.err
