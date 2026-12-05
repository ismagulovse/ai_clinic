# TASK-050 Implementation Plan

> **Для исполняющего агента:** выполнять шаги из `tasks.md` после явного утверждения студентом; сохранять проверки и решения в `.ai-log/TASK-050.md`. Разработка и независимое ревью идут в разных сеансах.

**Goal:** Версионированная общая схема пользователей, полисов, согласий и услуг, применяемая в тестовой MySQL при запуске единого backend.
**Architecture:** SQLAlchemy-модели принадлежат модулям «Доступ» и «Запись и расписание»; Alembic управляет двумя ревизиями одной MySQL. Runtime Compose выполняет `upgrade head` до Uvicorn и прекращает запуск при ошибке.
**Tech Stack:** Python 3.12, SQLAlchemy 2.1.10, Alembic 1.20.1, PyMySQL 1.2.4, MySQL 8.4.13, pytest 9.2.0, Docker Compose V2.
**Spec:** [spec.md](spec.md), [точная схема](data-model.md), [анализ влияния](impact.md). **Source:** [TASK-050](../../Lab-3/Задачи/TASK-050.md), зависимость TASK-049.

## Global Constraints

- `Lab-2/` и `Lab-3/Задачи/` не изменяются. Дополнения отражаются только в `docs/current/`.
- Одна MySQL, один backend, никаких API и бизнес-операций TASK-002/039/005/006.
- `TEST_DATABASE_URL` указывает на отдельную БД с суффиксом `_test`; тесты никогда не мигрируют обычную `DATABASE_URL` по умолчанию.
- В Git нет паролей и реальных пациентских данных; тестовые записи безличны.
- Проверки: build → unit → integration → Ruff → policy-check → отдельный `code-review`.

## Review Focus

1. `insurer_name='   '` и пустые обязательные значения — БД отклоняет их; интеграционный тест policy constraint.
2. Номера `'0000123'` и `'0000456'` — после roundtrip сохраняют ведущие нули.
3. Повтор `upgrade head` — не дублирует таблицы, миграции или исходные данные.
4. Применение ревизии B после вставки пациента, врача, полиса, документа и услуги в A — все строки и FK сохраняются.
5. Ошибка миграции/БД при Compose — backend не начинает обслуживать HTTP и не объявляется healthy; после восстановления запускается.

## Файлы и ответственность

| Путь | Ответственность |
|---|---|
| `backend/src/clinic_api/modules/access/models.py` | `UserAccount`, `Patient`, `Doctor`, `AdminProfile`, `ConsentForm`, `PatientConsent` на общем `Base` |
| `backend/src/clinic_api/modules/scheduling/models.py` | `InsurancePolicy`, `Service`, `DoctorService` на том же `Base` |
| `backend/src/clinic_api/models.py` | Импорт обеих групп моделей для регистрации `Base.metadata`; будущие задачи импортируют только модели владельца |
| `backend/alembic/env.py` | Подключить metadata и переданную тестовую connection, иначе URL из `Settings` |
| `backend/alembic/versions/001_common_core.py` | Ревизия A, первые восемь таблиц и ограничения |
| `backend/alembic/versions/002_doctor_service.py` | Ревизия B, составной PK/FK `doctor_service` |
| `backend/tests/unit/test_schema_metadata.py` | Состав metadata, названия ограничений, типы ключевых полей без MySQL |
| `backend/tests/integration/test_common_migrations.py` | Применение ревизий на отдельной живой MySQL, дубликаты/FK/CHECK/ведущие нули/сохранность данных |
| `backend/Dockerfile` | Alembic и ревизии в runtime; upgrade до запуска приложения |
| `backend/README.md`, корневой `README.md` | Команды миграции, тестирования, порядок startup и ограничение на данные |
| `docs/current/data-model.md`, три рабочие DBML | Согласование фактической схемы и дополнений Q02 |

## Task 1: зафиксировать контракт схемы

- [ ] Утверждённый студентом план и выбор `admin_profile`/`doctor.position`/`must_change_initial_password` записать в журнал до кода.
- [ ] Добавить unit-тест `test_schema_metadata.py`: перечислить 9 таблиц, тип `String` для номеров, PK/FK/UNIQUE и отсутствие `password`-колонки; сначала тест падает.
- [ ] Реализовать модели с именованными индексами и ограничениями согласно `data-model.md`; импорт моделей в `backend/src/clinic_api/models.py`, затем `alembic/env.py`.
- [ ] Повторить unit-тест; документировать размещение полей сотрудника в рабочей модели и DBML без правки снимка прошлых работ.

## Task 2: две ревизии Alembic

- [ ] Создать явную ревизию `001_common_core` с `down_revision=None`: восемь таблиц в порядке зависимости, CHECK/UNIQUE/FK; `downgrade` удаляет в обратном порядке и только на учебной БД.
- [ ] Создать явную `002_doctor_service` с `down_revision='001_common_core'`: таблица связи и оба `ON DELETE RESTRICT` FK. Никакого начального наполнения.
- [ ] В `env.py` принимать тестовую `config.attributes['connection']`; при её отсутствии строить соединение по `Settings`, чтобы тесты не подменяли обычную БД переменной окружения.
- [ ] Проверить `alembic history`, `alembic heads` (один head) и unit-тест metadata. Ревизии сверить с ORM по типам и nullable.

## Task 3: реальные тесты MySQL

- [ ] В `test_common_migrations.py` fixture через `TestSettings` проверяет изоляцию `TEST_DATABASE_URL`, получает отдельную connection и применяет A на чистой тестовой БД; перед очисткой удостоверяется, что это только созданные тестом таблицы/схема. Не использовать БД Compose с другими учебными данными.
- [ ] Тест A вставляет безличные account/patient/doctor/admin/policy/consent/service и проверяет PK/FK, дубликаты, CHECK, строковые номера; тесты до реализации ревизий должны падать.
- [ ] На заполненной A применить B, проверить сохранность всех исходных строк и `doctor_service`; повторить upgrade head и убедиться, что число строк и версия не изменились.
- [ ] Негативные проверки отсутствующих FK и повторной связи, а также `insurer_name=''/'   '`. Проверить одинаковость ORM metadata и фактических колонок через `Inspector`.

## Task 4: Compose и документация

- [ ] В runtime-стадию `backend/Dockerfile` добавить `alembic/` и `alembic.ini`; команда контейнера выполняет `alembic upgrade head && exec uvicorn clinic_api.main:app ...` (сигнал/exit Uvicorn сохраняется).
- [ ] На чистом тестовом Compose-томе `docker compose up --build -d --wait` создаёт таблицы; проверить `/api/health`. На повторном запуске данные остаются, а `alembic_version` не меняется. Имитировать ошибку подключения/миграции на отдельной тестовой среде и проверить, что backend не становится healthy.
- [ ] Обновить README точными командами локального Alembic и тестов, отметить, что заполнение услуг сделает TASK-039, а `downgrade` удаляет учебные данные и не используется на рабочем окружении.

## Verification and handoff

- [ ] В порядке конституции: `docker build --target runtime ./backend` → `uv run pytest -m 'not integration'` → живые тесты `test_common_migrations.py` и Compose → `uv run ruff check .` → `policy-check`. Зафиксировать команды и фактические результаты в журнале.
- [ ] Содержательный коммит `TASK-050`, независимый read-only `code-review`, решение студента по существенным замечаниям, исправления и повторные проверки.
- [ ] После итоговой приёмки студента слить `feature/TASK-050` в `main`; отметить статус исходной TASK-050. TASK-002/039/051 могут опираться на схему только после слияния.

**Решения до старта:** проектное расширение для полей сотрудника описано выше; студент должен явно утвердить его вместе с планом. При обнаружении противоречия источников, влияющего на схему, показать его студенту до соответствующего изменения.
