"""Shared MySQL connection infrastructure; no domain tables yet."""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str) -> Engine:
    return create_engine(
        database_url, pool_pre_ping=True, connect_args={"connect_timeout": 2}
    )


def database_is_available(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        # Never expose driver exceptions: they can contain connection credentials.
        return False
    return True
