from __future__ import annotations

from app.config import get_settings
from app.db.cassandra_store import cassandra_store
from app.db.elastic_store import elastic_store
from app.db.mongo_store import mongo_store
from app.db.postgres import probe_postgres
from app.db.qdrant_store import qdrant_store
from app.db.redis_store import redis_store


def check_all_databases() -> dict:
    settings = get_settings()
    services = [
        probe_postgres(),
        mongo_store.probe(),
        redis_store.probe(),
        elastic_store.probe(),
        cassandra_store.probe(),
        qdrant_store.probe(),
    ]
    any_down = any(s["status"] == "down" for s in services)
    any_fallback = any(s["status"] == "fallback" for s in services)
    overall = "unhealthy" if any_down else ("degraded_fallback" if any_fallback else "healthy")
    fallbacks = [s["name"] for s in services if s["status"] == "fallback"]
    return {
        "overall": overall,
        "demo_mode": settings.demo_mode,
        "mcp_provider": settings.mcp_provider,
        "annual_plan_enabled": settings.enable_annual_plan,
        "fallback_services": fallbacks,
        "databases": services,
    }
