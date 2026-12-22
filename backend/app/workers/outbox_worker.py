"""Transactional outbox worker & in-process WebSocket forecast broadcaster."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any
from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.cassandra_store import cassandra_store
from app.db.elastic_store import elastic_store
from app.db.models import Kitchen, OutboxEvent
from app.db.mongo_store import mongo_store
from app.db.postgres import SessionLocal
from app.db.qdrant_store import qdrant_store
from app.db.redis_store import redis_store
from app.domain.forecasting import build_forecast_from_db

logger = logging.getLogger("campus_meal_pass.outbox")


class ForecastBroadcaster:
    """Broadcasts live forecast updates to connected kitchen WebSocket clients."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, kitchen_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.setdefault(kitchen_id, set()).add(ws)

    def disconnect(self, kitchen_id: str, ws: WebSocket) -> None:
        conns = self._connections.get(kitchen_id)
        if conns and ws in conns:
            conns.remove(ws)

    async def broadcast(self, kitchen_id: str, message: dict[str, Any]) -> None:
        conns = list(self._connections.get(kitchen_id, set()))
        conns_all = list(self._connections.get("*", set()))
        dead: list[tuple[str, WebSocket]] = []
        for ws in conns:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append((kitchen_id, ws))
        for ws in conns_all:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(("*", ws))
        for key, ws in dead:
            self.disconnect(key, ws)


broadcaster = ForecastBroadcaster()


def index_kitchen_everywhere(db: Session, kitchen: Kitchen) -> None:
    """Project verified kitchen metadata & weekly menu dishes into ES and Qdrant."""
    profile = mongo_store.get_profile(kitchen.id)
    menu = mongo_store.get_weekly_menu(kitchen.id)
    dish_names: list[str] = []
    for day in menu.get("days", []):
        for meal_type in ["breakfast", "lunch", "dinner"]:
            item = day.get(meal_type)
            if not item:
                continue
            name = item.get("veg") if kitchen.is_pure_veg else (item.get("veg") or "")
            if name:
                dish_names.append(name)
                dish_doc = {
                    "id": f"{kitchen.id}:{day['day']}:{meal_type}:veg",
                    "kitchen_id": kitchen.id,
                    "kitchen_name": kitchen.name,
                    "name": name,
                    "description": item.get("description", ""),
                    "cuisine": ", ".join(profile.get("cuisine_tags", ["Homestyle"])),
                    "meal_type": meal_type,
                    "is_nonveg": False,
                    "tags": item.get("tags", []),
                    "day": day["day"],
                    "avg_rating": kitchen.avg_rating,
                }
                elastic_store.index_dish(dish_doc)
                qdrant_store.upsert_dish(dish_doc)
            if item.get("nonveg") and not kitchen.is_pure_veg:
                nv_name = item["nonveg"]
                dish_names.append(nv_name)
                dish_doc_nv = {
                    "id": f"{kitchen.id}:{day['day']}:{meal_type}:nonveg",
                    "kitchen_id": kitchen.id,
                    "kitchen_name": kitchen.name,
                    "name": nv_name,
                    "description": item.get("description", ""),
                    "cuisine": ", ".join(profile.get("cuisine_tags", ["Homestyle"])),
                    "meal_type": meal_type,
                    "is_nonveg": True,
                    "tags": [*item.get("tags", []), "non-veg"],
                    "day": day["day"],
                    "avg_rating": kitchen.avg_rating,
                }
                elastic_store.index_dish(dish_doc_nv)
                qdrant_store.upsert_dish(dish_doc_nv)

    elastic_store.index_kitchen({
        "id": kitchen.id,
        "name": kitchen.name,
        "tagline": kitchen.tagline,
        "area": kitchen.area,
        "latitude": kitchen.latitude,
        "longitude": kitchen.longitude,
        "is_pure_veg": kitchen.is_pure_veg,
        "hygiene_rating": kitchen.hygiene_rating,
        "avg_rating": kitchen.avg_rating,
        "total_ratings": kitchen.total_ratings,
        "onboarding_status": kitchen.onboarding_status,
        "cuisine_tags": profile.get("cuisine_tags", []),
        "dish_names": list(dict.fromkeys(dish_names)),
        "meal_types": ["breakfast", "lunch", "dinner"],
        "min_meal_paise": 5000,
    })


def process_pending_outbox(db: Session, limit: int = 50) -> list[dict[str, Any]]:
    """Idempotently process pending outbox rows and return forecast updates to broadcast."""
    events = list(
        db.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.status == "pending")
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
        ).all()
    )
    forecast_updates: list[dict[str, Any]] = []
    touched_kitchen_dates: set[tuple[str, str | None]] = set()

    for ev in events:
        try:
            payload = json.loads(ev.payload_json)
            if ev.event_type in {"meal_confirmed", "meal_skipped", "meal_paused", "meal_resumed", "subscription_created"}:
                kitchen_id = payload.get("kitchen_id")
                meal_date = payload.get("meal_date")
                if kitchen_id and meal_date:
                    cassandra_store.record_meal_event(
                        kitchen_id=kitchen_id,
                        meal_date=meal_date,
                        user_id=payload.get("user_id", ""),
                        meal_slot_id=payload.get("meal_slot_id", ev.aggregate_id),
                        meal_type=payload.get("meal_type", "lunch"),
                        is_nonveg=bool(payload.get("is_nonveg", False)),
                        event_type=ev.event_type,
                        amount_paise=int(payload.get("amount_paise", 0)),
                        details=payload,
                    )
                    touched_kitchen_dates.add((kitchen_id, meal_date))
                elif kitchen_id:
                    touched_kitchen_dates.add((kitchen_id, None))

            elif ev.event_type == "delivery_status_changed":
                cassandra_store.record_delivery_event(
                    order_id=payload.get("meal_slot_id", ev.aggregate_id),
                    kitchen_id=payload.get("kitchen_id", ""),
                    drop_point=payload.get("drop_point", ""),
                    status=payload.get("status", ""),
                    actor=payload.get("actor", "delivery_partner"),
                    details=payload,
                )

            elif ev.event_type in {"kitchen_updated", "menu_updated", "review_added"}:
                kitchen_id = payload.get("kitchen_id", ev.aggregate_id)
                kitchen = db.get(Kitchen, kitchen_id)
                if kitchen:
                    index_kitchen_everywhere(db, kitchen)

            ev.status = "processed"
            ev.attempts += 1
            ev.processed_at = datetime.now(timezone.utc)
        except Exception as exc:
            ev.attempts += 1
            ev.last_error = str(exc)[:300]
            if ev.attempts >= 5:
                ev.status = "failed"
            logger.warning("Outbox event %s failed: %s", ev.id, exc)

    db.commit()

    from datetime import date as date_cls
    for kid, mdate_str in touched_kitchen_dates:
        mdate = date_cls.fromisoformat(mdate_str) if mdate_str else None
        fc = build_forecast_from_db(db, kid, mdate)
        redis_store.publish(f"forecast:{kid}", fc)
        forecast_updates.append(fc)

    return forecast_updates


def run_worker_forever() -> None:
    settings = get_settings()
    logger.info("Outbox worker started (poll interval=%ss)", settings.outbox_poll_interval_seconds)
    while True:
        db = SessionLocal()
        try:
            process_pending_outbox(db)
        except Exception as exc:
            logger.error("Outbox loop error: %s", exc)
        finally:
            db.close()
        time.sleep(settings.outbox_poll_interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_worker_forever()
