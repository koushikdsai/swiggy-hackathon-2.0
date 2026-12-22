"""Cassandra adapter for high-volume append-only event history.
Tables:
- meal_events_by_kitchen_day ((kitchen_id, meal_date), event_time DESC)
- meal_events_by_user ((user_id, month), event_time DESC)
- delivery_events_by_order ((order_id), event_time ASC)
Falls back gracefully to in-memory event lists when Cassandra is unreachable.
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.config import get_settings


class CassandraStore:
    def __init__(self) -> None:
        self._session = None
        self._cluster = None
        self._connected = False
        self._last_error: str | None = None
        # Fallback stores matching Cassandra partition keys
        self._by_kitchen_day: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self._by_user_month: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self._by_order: dict[str, list[dict[str, Any]]] = {}
        self._connect()

    def _connect(self) -> None:
        settings = get_settings()
        try:
            from cassandra.cluster import Cluster  # type: ignore
            hosts = [h.strip() for h in settings.cassandra_hosts.split(",") if h.strip()]
            cluster = Cluster(hosts, port=settings.cassandra_port, connect_timeout=1.0)
            session = cluster.connect()
            session.set_keyspace(settings.cassandra_keyspace)
            self._cluster = cluster
            self._session = session
            self._connected = True
            self._last_error = None
        except Exception as exc:
            self._connected = False
            self._last_error = f"Fallback active ({type(exc).__name__}: Cassandra unreachable)"

    def reset_fallback(self) -> None:
        self._by_kitchen_day.clear()
        self._by_user_month.clear()
        self._by_order.clear()

    def record_meal_event(
        self,
        kitchen_id: str,
        meal_date: str,
        user_id: str,
        meal_slot_id: str,
        meal_type: str,
        is_nonveg: bool,
        event_type: str,
        amount_paise: int = 0,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        ev_id = str(uuid.uuid4())
        month = meal_date[:7]
        ev = {
            "event_id": ev_id,
            "kitchen_id": kitchen_id,
            "meal_date": meal_date,
            "user_id": user_id,
            "meal_slot_id": meal_slot_id,
            "meal_type": meal_type,
            "is_nonveg": is_nonveg,
            "event_type": event_type,
            "amount_paise": amount_paise,
            "details": details or {},
            "event_time": now.isoformat(),
        }
        self._by_kitchen_day.setdefault((kitchen_id, meal_date), []).insert(0, ev)
        self._by_user_month.setdefault((user_id, month), []).insert(0, ev)
        if self._connected and self._session is not None:
            try:
                details_str = json.dumps(details or {})
                self._session.execute(
                    """
                    INSERT INTO meal_events_by_kitchen_day
                    (kitchen_id, meal_date, event_time, event_id, meal_slot_id, user_id, meal_type, is_nonveg, event_type, details_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (kitchen_id, meal_date, now, ev_id, meal_slot_id, user_id, meal_type, is_nonveg, event_type, details_str),
                )
                self._session.execute(
                    """
                    INSERT INTO meal_events_by_user
                    (user_id, month, event_time, event_id, kitchen_id, meal_slot_id, meal_type, event_type, amount_paise, details_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, month, now, ev_id, kitchen_id, meal_slot_id, meal_type, event_type, amount_paise, details_str),
                )
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return ev

    def record_delivery_event(
        self,
        order_id: str,
        kitchen_id: str,
        drop_point: str,
        status: str,
        actor: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        ev_id = str(uuid.uuid4())
        ev = {
            "event_id": ev_id,
            "order_id": order_id,
            "kitchen_id": kitchen_id,
            "drop_point": drop_point,
            "status": status,
            "actor": actor,
            "details": details or {},
            "event_time": now.isoformat(),
        }
        self._by_order.setdefault(order_id, []).append(ev)
        if self._connected and self._session is not None:
            try:
                self._session.execute(
                    """
                    INSERT INTO delivery_events_by_order
                    (order_id, event_time, event_id, kitchen_id, drop_point, status, actor, details_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (order_id, now, ev_id, kitchen_id, drop_point, status, actor, json.dumps(details or {})),
                )
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return ev

    def get_kitchen_day_events(self, kitchen_id: str, meal_date: str, limit: int = 25) -> list[dict[str, Any]]:
        return self._by_kitchen_day.get((kitchen_id, meal_date), [])[:limit]

    def get_user_events(self, user_id: str, month: str, limit: int = 25) -> list[dict[str, Any]]:
        return self._by_user_month.get((user_id, month), [])[:limit]

    def probe(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        if self._connected and self._session is not None:
            try:
                self._session.execute("SELECT now() FROM system.local")
                return {
                    "name": "Cassandra",
                    "role": "Event history (kitchen/day, user/month, delivery timeline)",
                    "status": "connected",
                    "mode": "cassandra",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "message": "Connected to Cassandra",
                }
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return {
            "name": "Cassandra",
            "role": "Event history (kitchen/day, user/month, delivery timeline)",
            "status": "fallback",
            "mode": "in_memory",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "message": self._last_error or "Using in-memory partitioned event store",
        }


cassandra_store = CassandraStore()
