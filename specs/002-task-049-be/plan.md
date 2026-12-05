# Implementation Plan: TASK-049-BE — модульный сервер

**Branch**: `feature/TASK-049-BE` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)
**Input**: [TASK-049-BE](../../Lab-3/Задачи/TASK-049-BE.md), [TASK-049](../../Lab-3/Задачи/TASK-049.md), [анализ влияния](impact.md).
**Status**: план подготовлен; реализация начинается только после явного подтверждения студентом.

## Summary

Создать один сервер FastAPI с шестью пакетами предметных модулей, безопасным контрактом статуса API и MySQL, конфигурацией через окружение и пустой основой миграций. Результат нужен клиенту TASK-049-FE и Compose TASK-049-DOCKER. Бизнес-функции и предметные таблицы не входят.

## Technical Context

**Language/Version**: Python 3.12.
**Primary Dependencies**: FastAPI 0.165.1, Uvicorn 0.55.0, SQLAlchemy 2.1.10, Alembic 1.20.1, PyMySQL 1.2.4, pydantic-settings 2.16.4; точные версии транзитивных пакетов в `uv.lock`. Основания — [research.md](research.md) и [стек](../../.specify/memory/stack.md).
**Storage**: одна MySQL, для интеграционных проверок отдельная база `*_test`; предметных таблиц пока нет.
**Testing**: pytest 9.2.0 + FastAPI TestClient/HTTPX, Ruff 0.17.6; `uv sync --locked --all-groups`, затем unit, integration, lint.
**Target Platform**: локальный Windows/Linux с Python/uv; будущий контейнер Linux в TASK-049-DOCKER.
**Project Type**: серверная часть браузерной системы.
**Performance Goals**: численных целей для каркаса TASK-049-BE нет; проверка статуса не должна кэшировать ответ БД.
**Constraints**: один процесс приложения, шесть модулей, одна MySQL, URL БД только на сервере, без реальных секретов и предметных данных.
**Scale/Scope**: каркас для одной клиники; клиент, Docker, функции регистрации и предметные миграции выполняются отдельными задачами.

## Constitution Check

*Проверено до дизайна и после него.*

| Принцип | Решение в плане | Статус |
|---|---|---|
| I. Студент подтверждает план, агент меняет код | Сначала этот план и решение в `.ai-log/TASK-049-BE.md`; код после явного ответа | Выполнено для подготовки |
| II. Прослеживаемость | Исходная TASK-049 и подзадача BE указаны в spec/plan/tasks; результат нужен FE и Docker | Выполнено |
| III. Анализ до изменения | [impact.md](impact.md) сверяет карточки, исходные и рабочие архитектуру/правила/ADR; новые файлы только вне прошлых ЛР | Выполнено |
| IV. Порядок проверок | Сборка/установка → unit → integration → Ruff → `policy-check`; недоступное фиксировать в журнале | Запланировано |
| V. Ревью и приёмка | Коммиты `TASK-049-BE`, отдельное ревью, решение студента, слияние только после приёмки | Запланировано |

Противоречий с конституцией нет. Решение пользователя: материалы `Lab-2/` и `Lab-3/Задачи/` не изменять, новые файлы проекта создавать можно. Локальный HTTP не объявляется выполнением TASK-055.

## Project Structure

### Documentation

```text
specs/002-task-049-be/
  spec.md, impact.md, research.md, data-model.md, plan.md, tasks.md,
  quickstart.md, contracts/health.md, checklists/requirements.md
.ai-log/TASK-049-BE.md
```

### Source Code после подтверждения плана

```text
backend/
  pyproject.toml, uv.lock, .env.example, .gitignore, README.md
  alembic.ini
  alembic/env.py
  alembic/versions/
  src/clinic_api/
    __init__.py, main.py, settings.py, database.py, health.py, errors.py
    modules/
      __init__.py, registry.py
      access/router.py
      scheduling/router.py
      medical_records/router.py
      imports/router.py
      notifications/router.py
      reporting/router.py
  tests/
    conftest.py
    unit/test_app.py, unit/test_health.py, unit/test_errors.py
    integration/test_mysql_health.py
```

Каждый `router.py` объявляет точку подключения и краткую ответственность, без предметных маршрутов. `registry.py` подключает шесть маршрутизаторов к одному `FastAPI` в `main.py`. `settings.py` читает окружение; `database.py` владеет SQLAlchemy Engine и пустой метадатой; `health.py` выполняет `SELECT 1` и формирует ответ по [контракту](contracts/health.md); `errors.py` формирует безопасную общую ошибку. FE и Docker не входят в эту ветку.

## Design and Interfaces

- `create_app(settings: Settings | None = None) -> FastAPI` создаёт приложение. Настройки передаются явно в тестах; глобальный импорт не соединяется с БД.
- `Settings.database_url` обязателен и загружается из окружения/локального `.env`; пример содержит вымышленные значения. Ошибка отсутствия настройки возникает до запуска, без печати пароля.
- `GET /api/health` делает текущую проверку соединения: HTTP 200 с `database=ok` или HTTP 503 с `database=unavailable`. URL, исключение и стек не сериализуются. Подробности в [contracts/health.md](contracts/health.md).
- `TestSettings.test_database_url` используется только интеграционным тестом; отличен от обычного URL, имя БД заканчивается `_test`. При нарушении тест останавливается до подключения.
- Alembic ссылается на пустую `Base.metadata`, но миграция предметных таблиц не создаётся.
- Любой общий HTTP 500 имеет `error.code=internal_error` и постоянное безопасное сообщение. Непредвиденные ошибки покрыты тестом с исключением, содержащим строку подключения.

## Implementation Order

1. Подтвердить план; записать решение студента в `.ai-log/TASK-049-BE.md` до правок реализации.
2. Создать пакет и зафиксированные зависимости; проверить чистую установку и импорт.
3. Добавить настройки, единое приложение и шесть маршрутизаторов; тест структуры и запуска.
4. Добавить SQLAlchemy Engine, проверку MySQL, безопасный контракт статуса и его unit-тесты.
5. Добавить общий обработчик ошибок, защиту тестовой БД, пустую основу Alembic и интеграционный тест реальной MySQL.
6. Запустить проверки в порядке конституции, `policy-check`, зафиксировать команды/результаты, сделать коммит, независимое ревью и повторные проверки по решениям студента.

## Validation

Сценарии запуска описаны в [quickstart.md](quickstart.md). Критерий реального соединения нельзя закрывать mock-тестом. При недоступном локальном Docker или MySQL интеграционная проверка остаётся открытой до появления тестовой MySQL; факт не маскируется пропуском. Точные файлы и контрольные шаги — в [tasks.md](tasks.md).

## Complexity Tracking

Дополнительных сервисов и новых предметных абстракций нет; обоснование отступлений от конституции не требуется.
