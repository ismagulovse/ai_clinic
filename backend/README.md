# Clinic API scaffold (TASK-049-BE)

## Educational consent documents (TASK-003)

After Alembic, the runtime seeds three fictional educational consent revisions before Uvicorn starts. The seed is idempotent and refuses to overwrite an existing `(document_number, version)` with different metadata. Text files are immutable SHA-256-addressed package resources; a narrowly scoped `.gitattributes` rule preserves their bytes across Windows checkout. To seed a manually migrated local database, run `uv run python -m clinic_api.seed`.

`GET /api/access/consent-documents` returns exactly the three current, required revisions for the clinic date. `GET /api/access/consent-documents/{id}` reads an earlier revision by stable ID. An unavailable text, missing/ambiguous revision or database failure returns a safe 503; an unknown ID returns 404. Both endpoints are public, read-only and contain no patient information. Recording the patient's choice belongs to TASK-004.

Migration `004_immutable_consent_form` follows TASK-051 revision 003 and prevents UPDATE/DELETE of published consent rows with MySQL triggers. New revisions remain insertable. The local Compose MySQL sets `log_bin_trust_function_creators=1` so the application migration account can create those triggers while binary logging is enabled. An external MySQL must grant the migration account sufficient privilege or configure the same setting before upgrade. The seed runs after migration 004.

The TASK-003 integration tests require a distinct, empty, disposable `*_test` MySQL database, `TEST_DATABASE_URL`, and `TASK003_DEDICATED_TEST_DB=1`. They refuse a nonempty database and remove only tables they create: `uv run pytest -m integration tests/integration/test_consent_documents.py`. If a dedicated MySQL has binary logging enabled, its administrator must set `log_bin_trust_function_creators=1` for the trigger migration.

Requires Python 3.12, `uv`, and a local MySQL test instance. From `backend/`:

```sh
uv sync --locked --all-groups
cp .env.example .env
# Replace the fictional values in .env with local test credentials.
uv run uvicorn clinic_api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

`DATABASE_URL` is required at startup. It must be a server-side `mysql+pymysql://` URL. The example values are fictional. `.env` is ignored by Git. When Uvicorn is started directly, the app can start while MySQL is unavailable; the Compose runtime instead requires a successful migration first. `GET /api/health` returns `{"api":"ok","database":"ok"}` with HTTP 200 when MySQL answers `SELECT 1`, or `{"api":"ok","database":"unavailable"}` with HTTP 503 otherwise. An unexpected error returns HTTP 500 with `{"error":{"code":"internal_error","message":"Внутренняя ошибка сервера"}}`.

The six packages in `src/clinic_api/modules/` own access, scheduling, medical records, imports, notifications, and reporting. Each provides a router attached by `registry.py` to the same FastAPI app. TASK-002 adds patient registration to access; other business routes belong to later tasks. `alembic/` contains TASK-050 revisions for accounts, profiles, policies, consent versions, and services, followed by TASK-051 revision `003_schedule_appointment` for schedule slots and appointments. The schema has no sample people or service rows; TASK-039 will add the initial service catalog.

## Patient registration (TASK-002)

`POST /api/access/register` implements the [client contract](../specs/005-task-001/contracts/registration-api.md). Valid input creates `user_account(role=patient)` and `patient` in one transaction; the response is HTTP 201 with a string `patient_number` and `next_step=consents`. Mandatory consents, login, and booking rights are separate later tasks. The server validates fields independently of the form. Invalid input gives fixed HTTP 400 `invalid_registration`, duplicate login gives 409 `login_taken`, and unexpected failure gives the existing safe 500. Request bodies and passwords are not logged by application code; only an Argon2id hash is stored.

`CLINIC_TIMEZONE` defaults to `Europe/Moscow` and defines the server's calendar day for the birth-date check. For local frontend development use the matching `VITE_CLINIC_TIMEZONE`; Compose passes the same value to the server and frontend build. A non-default frontend zone is built into static assets, so rebuild the client after changing it.

TASK-002 integration tests require a separate, initially empty `*_test` database and `TASK002_DEDICATED_TEST_DB=1`; they refuse a database with existing tables and remove only tables created by the test. Point `DATABASE_URL` at a different database. Run `uv run pytest -m integration tests/integration/test_registration_mysql.py` only after configuring both URLs and the explicit guard.

The runtime container applies `alembic upgrade head` before starting Uvicorn. If migration fails, the API does not start. MySQL DDL is not an all-or-nothing transaction; back up any populated database before an upgrade. For a local dedicated database, run `uv run alembic upgrade head` from `backend/` with `DATABASE_URL` set. `uv run alembic current` shows the revision. Do not use `alembic downgrade base` on a database with data to keep.

TASK-050 integration tests require a **separate, empty, disposable** MySQL database with a name ending `_test`. Set `TEST_DATABASE_URL` to it, keep `DATABASE_URL` pointed at another database, and explicitly set `TASK050_DEDICATED_TEST_DB=1`. The test refuses to run if the database has any tables and removes only its own tables afterward:

```sh
TASK050_DEDICATED_TEST_DB=1 uv run pytest -m integration tests/integration/test_common_migrations.py
```

In PowerShell, set `$env:TASK050_DEDICATED_TEST_DB = '1'` first and run `uv run pytest -m integration tests/integration/test_common_migrations.py` on the next line.

The tests use fictional accounts, policies, and consent references. They never migrate the ordinary `DATABASE_URL`.

TASK-051 checks the next revision on a separate, **initially empty, disposable** MySQL database. Set `TEST_DATABASE_URL` to a different `*_test` database from `DATABASE_URL` and set `TASK051_DEDICATED_TEST_DB=1`. The test applies TASK-050, inserts fictional profiles/policy/service, then applies TASK-051 and checks the prior data, FK/UNIQUE constraints, cancellation history, nullable reason, late notice, and repeated upgrade. It removes only tables it created in that empty database:

```sh
TASK051_DEDICATED_TEST_DB=1 uv run pytest -m integration tests/integration/test_schedule_migrations.py
```

In PowerShell, set `$env:TASK051_DEDICATED_TEST_DB = '1'` before running `uv run pytest -m integration tests/integration/test_schedule_migrations.py`. The Compose runtime applies revision `003_schedule_appointment` automatically on startup; `uv run alembic heads` should list one head. This migration does not implement booking, patient limits, cancellations or notifications.

TASK-007 adds migration `005_auth_session` after TASK-003 `004_immutable_consent_form`. `PUBLIC_ORIGIN` must be the exact browser origin (for Vite development, `http://127.0.0.1:5173`; for Compose it is derived from `CLIENT_PORT`). Local HTTP is allowed only on loopback. Outside local loopback `PUBLIC_ORIGIN` must use HTTPS, which enables `Secure` on the cookie. POST `/api/access/login`, `/change-initial-password`, and `/logout` reject a missing or different `Origin`. The session expires after 30 minutes, is revoked in MySQL on logout and first-password change, and stores only a SHA-256 token fingerprint. Real 2FA remains outside TASK-007.

For live TASK-007 tests, use an initially empty, disposable database ending `_test`, distinct from `DATABASE_URL`; set `TEST_DATABASE_URL` and `TASK007_DEDICATED_TEST_DB=1`, then run `uv run pytest tests/integration/test_auth_mysql.py`. The test creates synthetic accounts and removes only its own tables. The regular Compose database is not a test target.

Checks, in project order:

```sh
uv sync --locked --all-groups
uv run pytest -m "not integration"
uv run pytest -m "integration and not integration_down"  # test MySQL running
# Stop the same test MySQL instance, then run:
uv run pytest -m integration_down
uv run ruff check .
```

Integration requires `TEST_DATABASE_URL` in the environment or local `.env`. Both URLs must use `mysql+pymysql`; the test URL must identify a separate host/port/database and name a database ending `_test`. Different credentials or query parameters do not make one database separate. The guard runs before any integration connection. Create the test database and grant a test-only account access before running the test. Missing or invalid configuration fails the test. Run the first integration command against the real test MySQL, stop that same MySQL instance externally, and run `integration_down` with the unchanged URL to verify HTTP 503. This check creates no clinic tables or medical data.

## Medical history schema (TASK-052)

Revision `006_medical_history` follows `005_auth_session` and adds `visit`, `visit_service`, `lab_result`, `visit_diagnosis`, `prescription`, `medical_document`, `review`, and `deletion_operation`. It creates no clinical API or file storage. `DECIMAL(20,8)` keeps educational measurements exact; document version links stay within one visit and kind. MySQL triggers reject document self-links and keep deletion snapshots and their journal row immutable. The later clinical and deletion tasks must enforce permissions, document content immutability, version acyclicity and operation transitions.

To test the migration, provide an **empty, disposable** database whose name ends in `_test`, set `TEST_DATABASE_URL` to it and `TASK052_DEDICATED_TEST_DB=1`, and keep `DATABASE_URL` pointed elsewhere. From `backend/`, run `uv run pytest -q tests/integration/test_medical_migrations.py`. The test migrates through `005` with fictional rows, applies `006`, checks constraints/triggers and clears only its dedicated database. It refuses a nonempty database. The database account needs permission to create MySQL triggers; a binary-logged test MySQL needs `log_bin_trust_function_creators=1` or equivalent privilege.

## Справочник услуг (TASK-039-CORE)

После Alembic существующая команда `python -m clinic_api.seed` в одной транзакции наполняет три учебных акта и четыре услуги. Повтор сохраняет ID; конфликт по фиксированному коду останавливает запуск без перезаписи. `GET /api/scheduling/services` возвращает публичный список; внутренний `get_service_by_code` читает код без создания услуги.

Адресный unit-тест: `pytest -q tests/unit/test_service_catalog.py`. Интеграционный тест требует отдельную пустую MySQL-БД с именем `*_test`, отличную от `DATABASE_URL`; задайте `TEST_DATABASE_URL` и `TASK039_DEDICATED_TEST_DB=1`, затем выполните `pytest -q tests/integration/test_service_catalog_mysql.py`. Тест отказывается работать с непустой БД. По решению студента от 2026-12-10 рутинный Compose-прогон для TASK-039-CORE опущен: Docker не является критерием этой задачи.
## First administrator (TASK-054)

After migrations on a new installation, run the server-only bootstrap command in an interactive terminal:

```sh
docker compose exec backend python -m clinic_api.bootstrap_admin_cli
```

Enter the login, full name, position, and initial password only at the prompts. Password input is hidden. Never put the initial password in command arguments, environment variables, shell history, Compose files, or logs. The command refuses noninteractive input, an existing administrator, or an occupied login. It creates the account and profile atomically and cannot reset an existing administrator. On first login, change the initial password before using protected operations.

For TASK-054 integration tests, use an **empty, disposable** MySQL database ending `_test`, distinct from `DATABASE_URL`. Set `TEST_DATABASE_URL` and `TASK054_DEDICATED_TEST_DB=1`, then run `uv run pytest tests/integration/test_bootstrap_admin_mysql.py` from `backend/`. The tests migrate and remove only their dedicated database tables. Use fictional credentials and never target the normal Compose database.

For TASK-005, `POST /api/access/staff` and `GET /api/access/staff` require a full admin session. The API contract is in `specs/017-task-005/contracts/staff-api.md`. Staff change their initial password using the TASK-007 route; the list contains no secrets.

TASK-012 policy API: `GET /api/scheduling/policies` and `POST /api/scheduling/policies` require a full patient session. The contract is `specs/028-task-012/contracts/policies-api.md`. Local booking eligibility is `check_policy_for_booking(db, patient_id, policy_id)`; it verifies ownership and format without an insurer request or status update.
