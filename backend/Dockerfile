FROM python:3.12-slim AS builder

WORKDIR /app
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

RUN python -m pip install --no-cache-dir uv==0.13.13
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM builder AS test
COPY tests ./tests
COPY alembic ./alembic
COPY alembic.ini ./
RUN uv sync --locked --all-groups
ENV PATH="/app/.venv/bin:$PATH"
CMD ["pytest", "-m", "not integration"]

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY alembic ./alembic
COPY alembic.ini ./
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m clinic_api.seed && exec uvicorn clinic_api.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers"]
