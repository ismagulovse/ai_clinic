# Проверка TASK-051 после утверждения и реализации

Этот документ задаёт план будущей проверки, а не результаты. Нужны работающий Docker Engine/Compose V2 и отдельная пустая БД с именем `*_test`; обычный том проекта и БД других агентов не очищать.

1. Из корня `backend/` проверить одну цепочку миграций: `uv run alembic history`, `uv run alembic heads` (ровно `003_schedule_appointment` после `002_doctor_service`).
2. Собрать runtime-образ `docker build --target runtime -t clinic-task051-runtime ./backend` из корня проекта; запустить unit-тесты `uv run pytest -m 'not integration'`.
3. С отдельными `DATABASE_URL` и `TEST_DATABASE_URL` (значения не печатать) и явным флагом выделенной БД выполнить `uv run pytest tests/integration/test_schedule_migrations.py -m integration -v` из `backend/`. Ожидаются сохранность профилей после 003, ограничения и причина/история отмен. Повтор `upgrade head` не меняет строки.
4. Поднять отдельный Compose-проект с иным `COMPOSE_PROJECT_NAME`/`CLIENT_PORT`: `docker compose up --build -d --wait`. Проверить `docker compose exec -T backend alembic current` (`003_schedule_appointment`) и HTTP 200 `/api/health`; после штатного `down/up` без `--volumes` безличная тестовая строка остаётся. Остановить только свой проект.
5. Запустить `uv run ruff check .`, `uv run alembic check` на выделенной тестовой БД, `policy-check`, `git diff --check` и убедиться, что `git diff main...HEAD -- Lab-2 Lab-3/Задачи` пуст.

Журнал `.ai-log/TASK-051.md` фиксирует фактические команды, версии, результаты и недоступные проверки. Наличие этой инструкции до реализации не означает, что проверки уже пройдены.
