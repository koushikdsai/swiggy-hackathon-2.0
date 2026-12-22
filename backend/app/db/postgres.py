from __future__ import annotations

import time
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

connect_args = {}
engine_kwargs = {"pool_pre_ping": True}

if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
    engine_kwargs = {"connect_args": connect_args}

engine = create_engine(settings.database_url, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)


def probe_postgres() -> dict:
    t0 = time.perf_counter()
    is_sqlite = settings.database_url.startswith("sqlite")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "name": "PostgreSQL",
            "role": "Source of truth (money, subscriptions, meal_slots, outbox)",
            "status": "fallback" if is_sqlite else "connected",
            "mode": "sqlite_local" if is_sqlite else "postgresql",
            "latency_ms": latency_ms,
            "message": (
                "Running on local SQLite (same SQLAlchemy schema; PostgreSQL configured in docker-compose.yml)"
                if is_sqlite
                else "Connected to PostgreSQL"
            ),
        }
    except Exception as exc:
        return {
            "name": "PostgreSQL",
            "role": "Source of truth (money, subscriptions, meal_slots, outbox)",
            "status": "down",
            "mode": "unavailable",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "message": str(exc)[:180],
        }
