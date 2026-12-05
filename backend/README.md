# Clinic API scaffold (TASK-049-BE)

Requires Python 3.12, `uv`, and a local MySQL test instance. From `backend/`:

```sh
uv sync --locked --all-groups
cp .env.example .env
# Replace the fictional values in .env with local test credentials.
uv run uvicorn clinic_api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

`DATABASE_URL` is required at startup. It must be a server-side `mysql+pymysql://` URL. The example values are fictional. `.env` is ignored by Git. The app can start while MySQL is unavailable. `GET /api/health` returns `{"api":"ok","database":"ok"}` with HTTP 200 when MySQL answers `SELECT 1`, or `{"api":"ok","database":"unavailable"}` with HTTP 503 otherwise. An unexpected error returns HTTP 500 with `{"error":{"code":"internal_error","message":"Внутренняя ошибка сервера"}}`.

The six packages in `src/clinic_api/modules/` own access, scheduling, medical records, imports, notifications, and reporting. Each provides a router attached by `registry.py` to the same FastAPI app. Domain routes and tables belong to later tasks. `alembic/` has empty metadata and no revisions.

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
