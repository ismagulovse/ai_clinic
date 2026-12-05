# TASK-002 Implementation Plan

> **For agentic workers:** выполнять [tasks.md](tasks.md) в `feature/TASK-002` только после явного утверждения студентом этого плана и записи решения в `.ai-log/TASK-002.md`. Для реализации и проверок использовать project-local `implement-task`, `test-and-fix`, `policy-check`; независимое `code-review` выполняет другой агент.

**Goal:** сделать существующую форму регистрации рабочим сквозным путём до атомарно сохранённого профиля пациента.

**Architecture:** один обработчик модуля «Доступ» использует существующий SQLAlchemy engine и две таблицы TASK-050 в одной транзакции. Валидатор и хешер отделены от HTTP; уникальный номер выводится из ID созданной учётной записи. Ошибки нового маршрута имеют фиксированное тело по контракту TASK-001.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, MySQL 8.4, `pwdlib[argon2]` с закреплённой версией в `uv.lock`, pytest; React/TypeScript для согласования дня в форме.

**Spec:** [spec.md](spec.md), [impact.md](impact.md), [registration-server.md](contracts/registration-server.md), [research.md](research.md).

## Global Constraints

- `Lab-2/` и 73 исходные карточки `Lab-3/Задачи/` не меняются; код лишь в новой рабочей ветке.
- Только модуль «Доступ» создаёт `user_account` и `patient`; один сервер и одна MySQL. Никаких сотрудников, согласий, входа или права бронирования в этой задаче.
- Контракт TASK-001: `POST /api/access/register`, успех только `201 {patient_number,next_step:'consents'}`, ошибки `400 invalid_registration` и `409 login_taken` с фиксированными сообщениями.
- Пароль не нормализуется и не логируется; в БД только Argon2id-хеш. В тестах используется безличный sentinel, не настоящий пароль.
- Интеграционные тесты запускаются только на отдельной пустой БД `*_test`, отличной от `DATABASE_URL`, с явной переменной подтверждения. Не запускать очистку чужой/общей БД.
- Проверки в порядке: сборка → unit → integration → Ruff/проверка типов → `policy-check` → независимое ревью → приёмка студента → merge.

## Review Focus

1. Ошибки FastAPI/Pydantic могут включить `input` с паролем: тест всех невалидных запросов проверяет отсутствие sentinel в HTTP и приложенческих логах.
2. Два параллельных запроса с одним логином: только один `201`, второй `409`, одна пара строк в БД.
3. Сбой после `flush` account: `session.begin()` откатывает и account, и patient; частичной регистрации нет.
4. Близость полуночи в разных часовых поясах: сервер и форма считают «сегодня» по клинике, а не по часам браузера.
5. Заполненный плохой контакт вместе с другим валидным: сервер отклоняет его; email-only разрешён; роль из тела не повышает права.

## File Map and Interfaces

| Файл | Ответственность |
|---|---|
| `backend/src/clinic_api/modules/access/schemas.py` | `RegistrationInput`, `RegistrationCreated`; trim/форматы/длины/контакты; `extra='ignore'` для неподдерживаемой роли |
| `backend/src/clinic_api/modules/access/passwords.py` | `hash_password(plain: str) -> str`, Argon2id через `PasswordHash.recommended()` |
| `backend/src/clinic_api/modules/access/registration.py` | `register_patient(session: Session, data: RegistrationInput) -> str`; вставка account, `flush`, строковый номер `str(user_id).zfill(6)`, вставка patient; без commit внутри |
| `backend/src/clinic_api/modules/access/router.py` | синхронный `POST /register`, одна транзакция, 201/400/409; роль всегда patient |
| `backend/src/clinic_api/main.py`, `backend/src/clinic_api/errors.py` | `app.state.settings`, локализованный обработчик `RequestValidationError`: для `/api/access/register` фиксированный 400, для прочих маршрутов прежний FastAPI-ответ |
| `backend/src/clinic_api/settings.py`, `backend/src/clinic_api/modules/access/dates.py` | `CLINIC_TIMEZONE` с default `Europe/Moscow`, проверка `ZoneInfo`; `clinic_today(zone: str, now: datetime | None = None) -> date` |
| `backend/pyproject.toml`, `backend/uv.lock` | закрепить `pwdlib[argon2]` и зависимости, использовать `uv add`/`uv lock` |
| `backend/tests/unit/test_registration.py`, `test_registration_errors.py` | pure-валидация, хеш и безопасный 400/500, дата/роль |
| `backend/tests/integration/test_registration_mysql.py` | живая отдельная MySQL: 201, пара, 409/race, откат, строковый номер, отсутствие raw password |
| `frontend/src/registration/date.ts`, `RegistrationPage.tsx`, `frontend/src/tests/registration-date.test.ts` | `clinicToday(now: Date, zone: string) -> string`; заменить browser-local дату в проверке и `max`, тест границы суток |
| `frontend/Dockerfile`, `docker-compose.yml`, `.env.example`, `frontend/.env.example`, README обоих компонентов | передать один `CLINIC_TIMEZONE` серверу и build-time `VITE_CLINIC_TIMEZONE` клиенту; указать пределы проверки |
| `specs/005-task-001/contracts/registration-api.md` | только при изменении утверждённого контракта; план совместим без правки |

## Execution Steps

### 1. Зафиксировать решение и безопасность входа

- [ ] Записать утверждение студента, включая safe 400 и часовой пояс, отдельным коммитом `.ai-log/TASK-002.md` до правок реализации.
- [ ] Добавить красные unit-тесты на пустые поля, несуществующую/будущую дату, плохие контакты, email-only и поле `role=admin`; сверить ожидаемые ошибки с [контрактом](contracts/registration-server.md).
- [ ] Реализовать `RegistrationInput`/валидаторы и `clinic_today`; тесты должны стать зелёными. Роль не читается из модели команды; дата сравнивается с днём клиники.
- [ ] Добавить тест на malformed JSON/отсутствующее поле с sentinel-паролем: ответ фиксированный `400 invalid_registration`, без `input`/sentinel; прежний `/api/health` не меняется. Реализовать ограниченный маршрутом обработчик и повторить тест.

### 2. Хеш и атомарная запись

- [ ] Добавить `pwdlib[argon2]` через `uv`, обновить lockfile. Unit-тест проверяет префикс `$argon2id$`, verify верного/неверного пароля и параметры PHC не слабее выбранного минимума OWASP.
- [ ] Добавить красный интеграционный тест на две строки, FK, роль patient, номер `000001`-типа, отсутствие исходного пароля в БД/ответе/приложенческом логе.
- [ ] Реализовать `register_patient(session, data)`; маршрут открывает `Session(app.state.engine)` и `session.begin()`. Внутри `flush` account даёт `user_id`; номер выводится без отдельного счётчика; patient вставляется до commit. После зелёного теста проверить тот же запрос через API.
- [ ] Добавить тесты повторного и конкурентного логина. Обработчик переводит только нарушение `uq_user_account_login`/MySQL 1062 в фиксированный 409; иные DB ошибки проходят в существующий безопасный 500. При 409 новых строк нет.
- [ ] Добавить тест со сбоем после `flush` account до patient (инъекция через SQLAlchemy event на вставке patient); транзакция откатывается, обе выборки пусты. Секреты не включаются в лог исключения.

### 3. Согласовать дату клиента и сервера

- [ ] Добавить красный TypeScript-тест для UTC-инстантов `2026-12-04T20:59:00Z` и `2026-12-04T21:01:00Z`: в `Europe/Moscow` это разные календарные дни; результат не зависит от зоны браузера.
- [ ] Реализовать `clinicToday` через `Intl.DateTimeFormat(...).formatToParts`, заменить `localToday()` в `RegistrationPage.tsx` и передать build-time зону из Compose. Настройки обеих сторон по умолчанию `Europe/Moscow`; README объясняет, что при изменении зоны клиент пересобирается.
- [ ] Проверить существующие 36 клиентских тестов, страницу `/register` на 360/1280 px и реальный POST через новый backend. Тестовые поля синтетические.

### 4. Полный цикл и приёмка

- [ ] Build runtime/backend и frontend → все unit-тесты → интеграционные тесты на отдельной MySQL и локальный Compose → Ruff/typecheck → `policy-check`; записать точные команды, результаты, ограничения и исправления в журнал.
- [ ] Коммит(ы) с `TASK-002`; независимый `code-review` отдельным агентом, решения студента по существенным замечаниям, повторные проверки принятых исправлений.
- [ ] После проверки шести критериев и итоговой приёмки студента слить `feature/TASK-002` в `main`; только тогда завершить первый сквозной сценарий из `planning/scenarios.md`.

## Decisions for Student Approval

1. Новый маршрут отвечает **безопасным фиксированным 400** на ошибки тела вместо FastAPI 422; роль из тела игнорируется, сервер создаёт только patient. Контракт TASK-001 остаётся прежним.
2. Сервер проверяет дату рождения по настраиваемому часовому поясу клиники (`Europe/Moscow` по умолчанию). TASK-002 также точечно меняет клиентскую подсказку даты и Compose build-конфигурацию, чтобы обе стороны использовали одну зону. Это затрагивает уже принятую форму TASK-001 как интеграционное исправление, без правки её исходной карточки.
3. Номер пациента выводится из выделенного `user_id` как строка с минимум шестью цифрами; пропуски после отката допустимы, повторное использование номера — нет. Пароль хешируется Argon2id через закреплённый `pwdlib[argon2]`.
