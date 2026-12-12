"""Interactive server-only command for the first administrator."""

import getpass
import sys

from clinic_api.database import make_engine
from clinic_api.modules.access.bootstrap_admin import (
    BootstrapAdminInput,
    BootstrapError,
    bootstrap_first_admin,
)
from clinic_api.settings import Settings


def main() -> int:
    if len(sys.argv) != 1 or not sys.stdin.isatty() or not sys.stderr.isatty():
        print("Запустите команду в интерактивном терминале без аргументов")
        return 2
    try:
        data = BootstrapAdminInput(
            login=input("Логин: "),
            full_name=input("ФИО: "),
            position=input("Должность: "),
            password=getpass.getpass("Начальный пароль: "),
        )
        settings = Settings()
        engine = make_engine(settings.database_url.get_secret_value())
        try:
            bootstrap_first_admin(engine, data)
        finally:
            engine.dispose()
    except BootstrapError as exc:
        print(str(exc))
        return 1
    except (EOFError, KeyboardInterrupt):
        print("Ввод прерван")
        return 1
    except Exception:
        # Driver and configuration exceptions may contain a DSN or password.
        print("Не удалось создать администратора; проверьте сервер и БД")
        return 1
    print("Первый администратор создан; смените пароль при входе")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
