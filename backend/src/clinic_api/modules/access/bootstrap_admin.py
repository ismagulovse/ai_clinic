"""One-time first administrator creation, owned by the access module."""

from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import AdminProfile, UserAccount
from clinic_api.modules.access.passwords import hash_password

_LOCK_NAME = "clinic:first_admin_bootstrap"


class BootstrapError(Exception):
    """Expected bootstrap refusal; its message contains no credentials."""


@dataclass(frozen=True)
class BootstrapAdminInput:
    login: str
    full_name: str
    position: str
    password: str

    def validated(self) -> "BootstrapAdminInput":
        login = self.login.strip()
        full_name = self.full_name.strip()
        position = self.position.strip()
        if (
            not login
            or len(login) > 191
            or not full_name
            or len(full_name) > 255
            or not position
            or len(position) > 120
            or not self.password.strip()
        ):
            raise BootstrapError("Проверьте заполнение и длину полей")
        return BootstrapAdminInput(login, full_name, position, self.password)


def bootstrap_first_admin(engine: Engine, data: BootstrapAdminInput) -> None:
    """Serialize the existence check and both inserts on one MySQL connection."""
    prepared = data.validated()
    with engine.connect() as connection:
        acquired = connection.scalar(
            text("SELECT GET_LOCK(:name, :timeout)"),
            {"name": _LOCK_NAME, "timeout": 5},
        )
        connection.commit()
        if acquired != 1:
            raise BootstrapError("Не удалось получить блокировку инициализации")
        try:
            with Session(bind=connection) as session, session.begin():
                if (
                    session.scalar(
                        select(UserAccount.user_id)
                        .where(UserAccount.role == "admin")
                        .limit(1)
                    )
                    is not None
                ):
                    raise BootstrapError("Администратор уже существует")
                if (
                    session.scalar(
                        select(UserAccount.user_id)
                        .where(UserAccount.login == prepared.login)
                        .limit(1)
                    )
                    is not None
                ):
                    raise BootstrapError("Логин уже занят")
                account = UserAccount(
                    login=prepared.login,
                    password_hash=hash_password(prepared.password),
                    role="admin",
                    is_active=True,
                    must_change_initial_password=True,
                )
                session.add(account)
                session.flush()
                session.add(
                    AdminProfile(
                        user_id=account.user_id,
                        full_name=prepared.full_name,
                        position=prepared.position,
                    )
                )
                session.flush()
        finally:
            try:
                connection.scalar(
                    text("SELECT RELEASE_LOCK(:name)"), {"name": _LOCK_NAME}
                )
                connection.commit()
            except Exception:
                connection.rollback()
                # Connection close releases the named lock even if RELEASE_LOCK failed.
