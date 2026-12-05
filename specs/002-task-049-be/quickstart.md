# Проверка TASK-049-BE

**Статус:** инструкция для выполнения после подтверждения плана и реализации.

1. Установить Python 3.12 и `uv`. В `backend/` выполнить `uv sync --locked --all-groups`. Скопировать `.env.example` в `.env` и указать локальный URL тестовой MySQL; `.env` не добавлять в Git.
2. Выполнить `uv run uvicorn clinic_api.main:app --app-dir src --host 127.0.0.1 --port 8000`. Сервер должен стартовать без предметных таблиц.
3. Запросить `http://127.0.0.1:8000/api/health`. С доступной MySQL ожидается HTTP 200 и `database=ok`; после остановки БД — HTTP 503 и `database=unavailable`, без реквизитов. Контракт: [health.md](contracts/health.md).
4. Выполнить в `backend/` `uv run pytest -m "not integration"`, затем с отдельной `TEST_DATABASE_URL` и работающей тестовой MySQL — `uv run pytest -m "integration and not integration_down"`. Остановить эту же MySQL, сохранить URL без изменений и выполнить `uv run pytest -m integration_down`; ожидается безопасный HTTP 503. Затем `uv run ruff check .`. Интеграционные проверки без `TEST_DATABASE_URL` должны завершаться ошибкой конфигурации, не «успехом».
5. Сопоставить шесть пакетов с [архитектурой](../../docs/current/architecture.md), проверить отсутствие предметных таблиц, действующих секретов и изменений в `Lab-2/` и `Lab-3/Задачи/`. Записать фактические команды и результаты в `.ai-log/TASK-049-BE.md`.

Сборка клиента и запуск Compose относятся к TASK-049-FE и TASK-049-DOCKER. Если локальная MySQL на этапе BE недоступна, критерий 3 остаётся открытым до реальной интеграционной проверки; успешный unit-тест его не заменяет.
