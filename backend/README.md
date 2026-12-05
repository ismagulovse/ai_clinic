# Clinic API scaffold (TASK-049-BE)

Requires Python 3.12, `uv`, and a local MySQL test instance. From `backend/`:

```sh
uv sync --locked --all-groups
cp .env.example .env
# Replace the fictional values in .env with local test credentials.
uv run uvicorn clinic_api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

`DATABASE_URL` is required at startup. It must be a server-side `mysql+pymysql://` URL. The example values are fictional. `.env` is ignored by Git. When Uvicorn is started directly, the app can start while MySQL is unavailable; the Compose runtime instead requires a successful migration first. `GET /api/health` returns `{"api":"ok","database":"ok"}` with HTTP 200 when MySQL answers `SELECT 1`, or `{"api":"ok","database":"unavailable"}` with HTTP 503 otherwise. An unexpected error returns HTTP 500 with `{"error":{"code":"internal_error","message":"Внутренняя ошибка сервера"}}`.

The six packages in `src/clinic_api/modules/` own access, scheduling, medical records, imports, notifications, and reporting. Each provides a router attached by `registry.py` to the same FastAPI app. Business routes belong to later tasks. `alembic/` contains TASK-050 revisions for accounts, profiles, policies, consent versions, and services, followed by TASK-051 revision `003_schedule_appointment` for schedule slots and appointments. The schema has no sample people or service rows; TASK-039 will add the initial service catalog.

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
