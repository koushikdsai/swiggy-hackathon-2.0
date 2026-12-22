"""Live kitchen demand forecasting computed from PostgreSQL & cached in Redis.
Always rebuildable from PostgreSQL ground truth.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Kitchen, MealSlot
from app.db.redis_store import redis_store
from app.domain.cutoff import tomorrow_ist


def suggested_prep_count(count: int, multiplier: float | None = None) -> int:
    mult = get_settings().prep_buffer_multiplier if multiplier is None else multiplier
    if count <= 0:
        return 0
    # Integer ceil when multiplier is 1.05 to avoid float precision surprises (e.g. 140 * 1.05 = 147.00000000000003)
    if abs(mult - 1.05) < 1e-9:
        return (count * 105 + 99) // 100
    return math.ceil(count * mult)


def build_forecast_from_db(db: Session, kitchen_id: str, target_date: date | None = None) -> dict[str, Any]:
    d = target_date or tomorrow_ist()
    kitchen = db.get(Kitchen, kitchen_id)
    slots = list(
        db.scalars(
            select(MealSlot).where(MealSlot.kitchen_id == kitchen_id, MealSlot.meal_date == d)
        ).all()
    )

    by_meal: dict[str, dict[str, Any]] = {}
    batches: dict[str, dict[str, int]] = {}
    total_to_cook = 0
    total_veg = 0
    total_nonveg = 0
    total_skipped = 0
    total_paused = 0
    total_confirmed_explicit = 0

    for mt in ["breakfast", "lunch", "dinner"]:
        ms = [s for s in slots if s.meal_type == mt]
        cook_slots = [s for s in ms if s.state in {"scheduled", "confirmed", "locked", "delivered"}]
        skipped_slots = [s for s in ms if s.state == "skipped"]
        paused_slots = [s for s in ms if s.state == "paused"]
        explicit_conf = [s for s in ms if s.state == "confirmed"]
        veg = sum(1 for s in cook_slots if not s.is_nonveg)
        nonveg = sum(1 for s in cook_slots if s.is_nonveg)
        cnt = len(cook_slots)
        by_meal[mt] = {
            "to_cook": cnt,
            "veg": veg,
            "nonveg": nonveg,
            "confirmed": len(explicit_conf),
            "scheduled": sum(1 for s in ms if s.state == "scheduled"),
            "skipped": len(skipped_slots),
            "paused": len(paused_slots),
            "suggested_prep": suggested_prep_count(cnt),
        }
        total_to_cook += cnt
        total_veg += veg
        total_nonveg += nonveg
        total_skipped += len(skipped_slots)
        total_paused += len(paused_slots)
        total_confirmed_explicit += len(explicit_conf)

    # Delivery batches grouped by drop_point for all cooked meals
    for s in slots:
        if s.state not in {"scheduled", "confirmed", "locked", "delivered"}:
            continue
        b = batches.setdefault(s.drop_point, {"total": 0, "veg": 0, "nonveg": 0, "breakfast": 0, "lunch": 0, "dinner": 0})
        b["total"] += 1
        b["veg" if not s.is_nonveg else "nonveg"] += 1
        b[s.meal_type] += 1

    payload = {
        "kitchen_id": kitchen_id,
        "kitchen_name": kitchen.name if kitchen else kitchen_id,
        "meal_date": d.isoformat(),
        "is_sample_data": get_settings().demo_mode,
        "totals": {
            "to_cook": total_to_cook,
            "veg": total_veg,
            "nonveg": total_nonveg,
            "confirmed_explicit": total_confirmed_explicit,
            "skipped": total_skipped,
            "paused": total_paused,
            "suggested_prep": suggested_prep_count(total_to_cook),
        },
        "by_meal": by_meal,
        "batches": [
            {"drop_point": dp, **vals} for dp, vals in sorted(batches.items(), key=lambda x: x[0])
        ],
    }
    redis_store.set_forecast_cache(kitchen_id, d.isoformat(), payload)
    return payload


def get_forecast(db: Session, kitchen_id: str, target_date: date | None = None, force_rebuild: bool = False) -> dict[str, Any]:
    d = target_date or tomorrow_ist()
    if not force_rebuild:
        cached = redis_store.get_forecast_cache(kitchen_id, d.isoformat())
        if cached:
            return cached
    return build_forecast_from_db(db, kitchen_id, d)
