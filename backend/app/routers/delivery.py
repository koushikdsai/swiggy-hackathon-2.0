from __future__ import annotations

import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Kitchen, MealSlot, OutboxEvent, User
from app.db.postgres import get_db
from app.domain.auth import require_role
from app.domain.cutoff import tomorrow_ist
from app.workers.outbox_worker import process_pending_outbox

router = APIRouter(prefix="/api/delivery", tags=["delivery"])

VALID_STATUSES = ["preparing", "picked_up", "arrived", "delivered"]


class StatusUpdateRequest(BaseModel):
    status: str


class HandoverVerifyRequest(BaseModel):
    code: str


@router.get("/batches")
def list_delivery_batches(user: User = Depends(require_role("delivery", "admin")), db: Session = Depends(get_db)):
    tmr = tomorrow_ist()
    slots = list(
        db.scalars(
            select(MealSlot)
            .where(MealSlot.meal_date == tmr, MealSlot.state.in_(["scheduled", "confirmed", "locked", "delivered"]))
            .order_by(MealSlot.drop_point.asc(), MealSlot.time_slot.asc())
        ).all()
    )
    kitchen_names = {k.id: k.name for k in db.scalars(select(Kitchen)).all()}
    student_names = {u.id: u.full_name for u in db.scalars(select(User)).all()}

    groups: dict[tuple[str, str], list[dict]] = {}
    for s in slots:
        key = (s.drop_point, s.time_slot)
        groups.setdefault(key, []).append({
            "id": s.id,
            "student_name": student_names.get(s.user_id, "Student"),
            "kitchen_name": kitchen_names.get(s.kitchen_id, s.kitchen_id),
            "meal_type": s.meal_type,
            "dish_name": s.dish_name,
            "is_nonveg": s.is_nonveg,
            "delivery_status": s.delivery_status,
            "state": s.state,
            "handover_hint": f"••{s.handover_code[-2:]}",  # Never leak full code to rider before student shares it
        })

    batches = [
        {
            "drop_point": dp,
            "time_slot": ts,
            "count": len(orders),
            "orders": orders[:15],  # Compact view per batch for fast mobile UX
            "total_orders": len(orders),
        }
        for (dp, ts), orders in sorted(groups.items())
    ]
    return {"meal_date": tmr.isoformat(), "batches": batches}


@router.post("/orders/{slot_id}/status")
def update_delivery_status(
    slot_id: str,
    body: StatusUpdateRequest,
    user: User = Depends(require_role("delivery", "admin")),
    db: Session = Depends(get_db),
):
    if body.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Status must be one of {VALID_STATUSES}")
    slot = db.get(MealSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Order slot not found")
    slot.delivery_status = body.status
    if body.status == "delivered":
        slot.state = "delivered"
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="delivery_status_changed",
        aggregate_id=slot.id,
        payload_json=json.dumps({
            "meal_slot_id": slot.id,
            "kitchen_id": slot.kitchen_id,
            "drop_point": slot.drop_point,
            "status": body.status,
            "actor": user.full_name,
        }),
    ))
    db.commit()
    process_pending_outbox(db)
    return {"order_id": slot.id, "delivery_status": slot.delivery_status, "state": slot.state}


@router.post("/orders/{slot_id}/handover")
def verify_handover_code(
    slot_id: str,
    body: HandoverVerifyRequest,
    user: User = Depends(require_role("delivery", "admin")),
    db: Session = Depends(get_db),
):
    slot = db.get(MealSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Order slot not found")
    if body.code.strip() != slot.handover_code:
        raise HTTPException(status_code=400, detail="Handover code mismatch. Ask the student for their 4-digit code.")
    slot.delivery_status = "delivered"
    slot.state = "delivered"
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="delivery_status_changed",
        aggregate_id=slot.id,
        payload_json=json.dumps({
            "meal_slot_id": slot.id,
            "kitchen_id": slot.kitchen_id,
            "drop_point": slot.drop_point,
            "status": "delivered",
            "actor": f"{user.full_name} (handover code verified)",
        }),
    ))
    db.commit()
    process_pending_outbox(db)
    return {"order_id": slot.id, "verified": True, "delivery_status": "delivered", "state": "delivered"}
