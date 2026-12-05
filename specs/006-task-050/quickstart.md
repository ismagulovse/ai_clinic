# План проверки TASK-050

Только после утверждения плана и реализации, на отдельной пустой MySQL `*_test` без рабочих или чужих учебных данных:

1. `uv sync --locked --all-groups` в `backend/`, создать локальный игнорируемый `.env` с `DATABASE_URL` и отдельным `TEST_DATABASE_URL`; сравнение URL выполняет `TestSettings`.
2. `uv run alembic heads` — один head; `uv run pytest -m 'not integration'` — unit-тесты без живой БД.
3. `uv run pytest -m integration tests/integration/test_common_migrations.py` — последовательные A, B, повтор head, UNIQUE/FK/CHECK и сохранность заполненных строк. Журнал фиксирует версию MySQL и результат; конкретные значения паролей не записывает.
4. `docker compose up --build -d --wait` на чистом учебном томе — три healthy-сервиса; `docker compose exec backend alembic current` показывает head; `/api/health` — HTTP 200. Повтор запуска сохраняет безличный маркер. При отдельной имитации ошибки миграции backend не здоров и не принимает запросы.
5. `uv run ruff check .`, затем `policy-check` по правилам 1, 2, 7, 13 и конституции. `git diff main...HEAD --name-only -- Lab-2 Lab-3/Задачи` пустой.

Нельзя выполнять тестовые очистки и downgrade на томе, где остались данные от TASK-049 или других задач. Для интеграционных тестов создать собственную пустую БД и удалить только её после проверки.
