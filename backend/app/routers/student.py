from __future__ import annotations

import json
import random
import uuid
from datetime import date, timedelta
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.elastic_store import elastic_store
from app.db.models import (
    Complaint,
    CreditLedger,
    Kitchen,
    MealSlot,
    OutboxEvent,
    Payment,
    Subscription,
    User,
)
from app.db.mongo_store import mongo_store
from app.db.postgres import get_db
from app.db.qdrant_store import qdrant_store
from app.db.redis_store import redis_store
from app.domain.auth import get_current_user, require_role
from app.domain.cutoff import (
    can_modify_meal,
    compute_pause_extension,
    cutoff_for_meal,
    is_meal_locked,
    next_modifiable_date,
    tomorrow_ist,
)
from app.domain.pricing import DURATIONS, MEAL_SLOTS_DEFAULT, quote_plan
from app.workers.outbox_worker import broadcaster, process_pending_outbox

router = APIRouter(prefix="/api/student", tags=["student"])


class PlanQuoteRequest(BaseModel):
    kitchen_id: str
    duration_key: str = "15d"
    meal_types: list[str] = ["lunch", "dinner"]
    is_nonveg: bool = False
    use_student_discount: bool | None = None


class CheckoutRequest(BaseModel):
    kitchen_id: str
    duration_key: str = "15d"
    meal_types: list[str] = ["lunch", "dinner"]
    is_nonveg: bool = False
    start_date: str | None = None  # YYYY-MM-DD, defaults to tomorrow IST
    drop_point: str = "Hostel Block A"
    time_slot: str = "12:30 - 01:30 PM"
    payment_method: str = "UPI_MOCK"  # UPI_MOCK | WALLET_MOCK
    use_credits: bool = True


class RatingRequest(BaseModel):
    rating: int
    comment: str = ""


class ComplaintRequest(BaseModel):
    meal_slot_id: str | None = None
    kitchen_id: str | None = None
    category: str = "Quality"
    description: str


class MealNoteRequest(BaseModel):
    note: str = ""


@router.get("/kitchens")
def list_verified_kitchens(
    q: str = Query(default=""),
    veg_only: bool = Query(default=False),
    meal_type: str | None = Query(default=None),
    max_price_paise: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    search_res = elastic_store.search_kitchens(
        q=q, veg_only=veg_only, meal_type=meal_type, max_price_paise=max_price_paise
    )
    # Cross-check with PostgreSQL source of truth so unverified kitchens are NEVER shown
    verified_rows = {
        k.id: k for k in db.scalars(select(Kitchen).where(Kitchen.onboarding_status == "verified")).all()
    }
    items = []
    for row in search_res["items"]:
        k = verified_rows.get(row["id"])
        if not k:
            continue
        profile = mongo_store.get_profile(k.id)
        items.append({
            "id": k.id,
            "name": k.name,
            "tagline": k.tagline,
            "area": k.area,
            "distance_km": row["distance_km"],
            "is_pure_veg": k.is_pure_veg,
            "hygiene_rating": k.hygiene_rating,
            "avg_rating": k.avg_rating,
            "total_ratings": k.total_ratings,
            "cuisine_tags": profile.get("cuisine_tags", []),
            "photos": profile.get("photos", []),
            "min_meal_paise": 5000,
        })
    return {
        "kitchens": items,
        "engine": search_res["engine"],
        "fallback_message": search_res["fallback_message"],
        "autocomplete": elastic_store.autocomplete(q) if len(q.strip()) >= 2 else [],
    }


@router.get("/recommendations")
def semantic_recommendations(
    q: str = Query(default="something light and South Indian"),
    veg_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    verified_ids = {
        k.id for k in db.scalars(select(Kitchen).where(Kitchen.onboarding_status == "verified")).all()
    }
    res = qdrant_store.recommend(query=q, veg_only=veg_only, verified_kitchen_ids=verified_ids, limit=6)
    return res


@router.get("/kitchens/{kitchen_id}")
def get_kitchen_detail(kitchen_id: str, db: Session = Depends(get_db)):
    k = db.get(Kitchen, kitchen_id)
    if not k or k.onboarding_status != "verified":
        raise HTTPException(status_code=404, detail="Verified kitchen not found")
    settings = get_settings()
    available_durations = [
        {"key": key, **meta}
        for key, meta in DURATIONS.items()
        if not meta["feature_flagged"] or settings.enable_annual_plan
    ]
    return {
        "kitchen": {
            "id": k.id,
            "name": k.name,
            "tagline": k.tagline,
            "area": k.area,
            "distance_km": k.distance_km,
            "is_pure_veg": k.is_pure_veg,
            "hygiene_rating": k.hygiene_rating,
            "avg_rating": k.avg_rating,
            "total_ratings": k.total_ratings,
            "fssai_number": k.fssai_number,
        },
        "profile": mongo_store.get_profile(k.id),
        "weekly_menu": mongo_store.get_weekly_menu(k.id),
        "reviews": mongo_store.get_reviews(k.id),
        "available_durations": available_durations,
        "pricing_label": "Sample pricing",
    }


@router.post("/plan/quote")
def get_plan_quote(body: PlanQuoteRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    k = db.get(Kitchen, body.kitchen_id)
    if not k or k.onboarding_status != "verified":
        raise HTTPException(status_code=404, detail="Verified kitchen not found")
    if k.is_pure_veg and body.is_nonveg:
        raise HTTPException(status_code=400, detail="This kitchen is pure veg.")
    is_ver = user.is_student_verified if body.use_student_discount is None else bool(body.use_student_discount and user.is_student_verified)
    try:
        q = quote_plan(body.duration_key, body.meal_types, body.is_nonveg, is_ver)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return q.__dict__


@router.post("/checkout")
async def checkout_subscription(
    body: CheckoutRequest,
    user: User = Depends(require_role("student", "admin")),
    db: Session = Depends(get_db),
):
    k = db.get(Kitchen, body.kitchen_id)
    if not k or k.onboarding_status != "verified":
        raise HTTPException(status_code=404, detail="Verified kitchen not found")
    if k.is_pure_veg and body.is_nonveg:
        raise HTTPException(status_code=400, detail="This kitchen is pure veg.")

    try:
        q = quote_plan(body.duration_key, body.meal_types, body.is_nonveg, user.is_student_verified)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    start = date.fromisoformat(body.start_date) if body.start_date else next_modifiable_date()
    end = start + timedelta(days=q.days - 1)
    credits_applied = min(user.credit_balance_paise, q.total_paid_paise) if body.use_credits else 0
    payable_paise = q.total_paid_paise - credits_applied

    sub_id = f"sub_{uuid.uuid4().hex[:10]}"
    sub = Subscription(
        id=sub_id,
        user_id=user.id,
        kitchen_id=k.id,
        duration_key=q.duration_key,
        days_total=q.days,
        meal_types_csv=",".join(q.meal_types),
        is_nonveg=q.is_nonveg,
        is_student_verified=user.is_student_verified,
        start_date=start,
        end_date=end,
        status="active",
        drop_point=body.drop_point.strip() or "Hostel Block A",
        time_slot=body.time_slot,
        total_paid_paise=q.total_paid_paise,
    )
    db.add(sub)

    if credits_applied > 0:
        user.credit_balance_paise -= credits_applied
        db.add(CreditLedger(
            id=f"led_{uuid.uuid4().hex[:10]}",
            user_id=user.id,
            event_type="plan_credit_used",
            amount_paise=-credits_applied,
            idempotency_key=f"sub-credit-{sub_id}",
            note=f"Applied meal credits to subscription {sub_id}",
        ))

    pay = Payment(
        id=f"pay_{uuid.uuid4().hex[:10]}",
        user_id=user.id,
        subscription_id=sub_id,
        amount_paise=payable_paise,
        method=body.payment_method,
        status="simulated_paid",
        reference_id=f"SIM-{uuid.uuid4().hex[:8].upper()}",
    )
    db.add(pay)

    # Create MealSlot rows for the full plan duration using kitchen's Mongo weekly menu
    menu = mongo_store.get_weekly_menu(k.id).get("days", [])
    rng = random.Random(sub_id)
    for offset in range(q.days):
        mdate = start + timedelta(days=offset)
        day_obj = menu[mdate.weekday() % len(menu)] if menu else {}
        for mt in q.meal_types:
            mobj = day_obj.get(mt) if day_obj else None
            dish = ((mobj.get("nonveg") or mobj["veg"]) if q.is_nonveg else mobj["veg"]) if mobj else f"Chef's {mt} thali"
            db.add(MealSlot(
                id=f"ms_{sub_id}_{mdate.isoformat()}_{mt[0]}",
                subscription_id=sub_id,
                user_id=user.id,
                kitchen_id=k.id,
                meal_date=mdate,
                meal_type=mt,
                is_nonveg=q.is_nonveg,
                dish_name=dish,
                list_price_paise=q.per_meal_list_paise[mt],
                paid_price_paise=q.per_meal_paid_paise[mt],
                state="scheduled",
                drop_point=sub.drop_point,
                time_slot=MEAL_SLOTS_DEFAULT[mt],
                delivery_status="scheduled",
                handover_code=f"{rng.randint(1000, 9999)}",
            ))

    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="subscription_created",
        aggregate_id=sub_id,
        payload_json=json.dumps({
            "kitchen_id": k.id,
            "user_id": user.id,
            "meal_date": start.isoformat(),
            "subscription_id": sub_id,
            "amount_paise": q.total_paid_paise,
        }),
    ))
    db.commit()

    updates = process_pending_outbox(db)
    for fc in updates:
        await broadcaster.broadcast(fc["kitchen_id"], fc)

    return {
        "subscription_id": sub_id,
        "payment_status": "simulated_paid",
        "reference_id": pay.reference_id,
        "amount_charged_paise": payable_paise,
        "credits_applied_paise": credits_applied,
        "total_plan_value_paise": q.total_paid_paise,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
    }


@router.get("/pass")
def get_my_meal_pass(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    subs = list(
        db.scalars(
            select(Subscription)
            .where(Subscription.user_id == user.id)
            .order_by(Subscription.created_at.desc())
        ).all()
    )
    active_sub = subs[0] if subs else None
    slots_out = []
    kitchen_name = ""
    if active_sub:
        k = db.get(Kitchen, active_sub.kitchen_id)
        kitchen_name = k.name if k else active_sub.kitchen_id
        slots = list(
            db.scalars(
                select(MealSlot)
                .where(MealSlot.subscription_id == active_sub.id)
                .order_by(MealSlot.meal_date.asc(), MealSlot.meal_type.asc())
            ).all()
        )
        for s in slots:
            cutoff_dt = cutoff_for_meal(s.meal_date)
            slots_out.append({
                "id": s.id,
                "meal_date": s.meal_date.isoformat(),
                "meal_type": s.meal_type,
                "is_nonveg": s.is_nonveg,
                "dish_name": s.dish_name,
                "list_price_paise": s.list_price_paise,
                "paid_price_paise": s.paid_price_paise,
                "state": s.state,
                "drop_point": s.drop_point,
                "time_slot": s.time_slot,
                "delivery_status": s.delivery_status,
                "handover_code": s.handover_code,
                "rating": s.rating,
                "rating_comment": s.rating_comment,
                "mcp_order_id": s.mcp_order_id,
                "note_to_kitchen": redis_store.get(f"meal_note:{s.id}") or "",
                "cutoff_ist": cutoff_dt.isoformat(),
                "is_locked": is_meal_locked(s.meal_date) or s.state in {"locked", "delivered"},
                "can_modify": can_modify_meal(s.meal_date, s.state) and active_sub.status == "active",
            })

    ledger = list(
        db.scalars(
            select(CreditLedger)
            .where(CreditLedger.user_id == user.id)
            .order_by(CreditLedger.created_at.desc())
            .limit(30)
        ).all()
    )
    complaints = list(
        db.scalars(
            select(Complaint)
            .where(Complaint.user_id == user.id)
            .order_by(Complaint.created_at.desc())
            .limit(10)
        ).all()
    )

    return {
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "phone": user.phone,
            "email": user.email,
            "is_student_verified": user.is_student_verified,
            "credit_balance_paise": user.credit_balance_paise,
        },
        "subscription": (
            {
                "id": active_sub.id,
                "kitchen_id": active_sub.kitchen_id,
                "kitchen_name": kitchen_name,
                "duration_key": active_sub.duration_key,
                "days_total": active_sub.days_total,
                "meal_types": active_sub.meal_types_csv.split(","),
                "is_nonveg": active_sub.is_nonveg,
                "is_student_verified": active_sub.is_student_verified,
                "start_date": active_sub.start_date.isoformat(),
                "end_date": active_sub.end_date.isoformat(),
                "paused_days": active_sub.paused_days,
                "status": active_sub.status,
                "drop_point": active_sub.drop_point,
                "total_paid_paise": active_sub.total_paid_paise,
            }
            if active_sub
            else None
        ),
        "tomorrow_date": tomorrow_ist().isoformat(),
        "next_modifiable_date": next_modifiable_date().isoformat(),
        "meal_slots": slots_out,
        "credit_ledger": [
            {
                "id": l.id,
                "event_type": l.event_type,
                "amount_paise": l.amount_paise,
                "note": l.note,
                "created_at": l.created_at.isoformat(),
            }
            for l in ledger
        ],
        "complaints": [
            {
                "id": c.id,
                "category": c.category,
                "description": c.description,
                "status": c.status,
                "refund_paise": c.refund_paise,
                "created_at": c.created_at.isoformat(),
            }
            for c in complaints
        ],
    }


@router.post("/meals/{slot_id}/skip")
async def skip_meal_slot(
    slot_id: str,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slot = db.get(MealSlot, slot_id)
    if not slot or slot.user_id != user.id:
        raise HTTPException(status_code=404, detail="Meal slot not found")
    sub = db.get(Subscription, slot.subscription_id)
    if not sub or sub.status == "paused":
        raise HTTPException(status_code=409, detail="Resume your paused plan before skipping meals.")
    if is_meal_locked(slot.meal_date) or slot.state in {"locked", "delivered"}:
        raise HTTPException(status_code=409, detail="Cut-off (9:00 PM IST previous day) has passed; meal is locked.")

    # Idempotency guard #1: already skipped
    if slot.state == "skipped":
        return {
            "meal_slot_id": slot.id,
            "state": slot.state,
            "credit_added_paise": 0,
            "credit_balance_paise": user.credit_balance_paise,
            "idempotent_replay": True,
            "message": "Already skipped — no duplicate credit added.",
        }

    # Idempotency guard #2: Redis lock / key deduplication
    idem_key = idempotency_key or f"skip:{slot.id}"
    lock_key = f"idem:skip:{slot.id}"
    if not redis_store.set_nx_ex(lock_key, "1", 5):
        return {
            "meal_slot_id": slot.id,
            "state": slot.state,
            "credit_added_paise": 0,
            "credit_balance_paise": user.credit_balance_paise,
            "idempotent_replay": True,
            "message": "Concurrent skip request deduplicated.",
        }

    ledger_idem = f"skip-credit:{slot.id}:{idem_key}" if idempotency_key else f"skip-credit:{slot.id}:{uuid.uuid4().hex[:6]}"
    slot.state = "skipped"
    credit_paise = slot.paid_price_paise  # NEVER list price
    user.credit_balance_paise += credit_paise

    db.add(CreditLedger(
        id=f"led_{uuid.uuid4().hex[:10]}",
        user_id=user.id,
        meal_slot_id=slot.id,
        event_type="skip_credit",
        amount_paise=credit_paise,
        idempotency_key=ledger_idem,
        note=f"Skipped {slot.meal_type} on {slot.meal_date.isoformat()} (paid price credited)",
    ))
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="meal_skipped",
        aggregate_id=slot.id,
        payload_json=json.dumps({
            "kitchen_id": slot.kitchen_id,
            "user_id": user.id,
            "meal_slot_id": slot.id,
            "meal_date": slot.meal_date.isoformat(),
            "meal_type": slot.meal_type,
            "is_nonveg": slot.is_nonveg,
            "amount_paise": credit_paise,
        }),
    ))
    db.commit()
    redis_store.delete(lock_key)

    updates = process_pending_outbox(db)
    for fc in updates:
        await broadcaster.broadcast(fc["kitchen_id"], fc)

    return {
        "meal_slot_id": slot.id,
        "state": "skipped",
        "credit_added_paise": credit_paise,
        "credit_balance_paise": user.credit_balance_paise,
        "idempotent_replay": False,
        "message": f"Skipped! ₹{credit_paise / 100:.2f} (exact paid price) credited.",
    }


@router.post("/meals/{slot_id}/confirm")
async def confirm_meal_slot(
    slot_id: str,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slot = db.get(MealSlot, slot_id)
    if not slot or slot.user_id != user.id:
        raise HTTPException(status_code=404, detail="Meal slot not found")
    sub = db.get(Subscription, slot.subscription_id)
    if not sub or sub.status == "paused":
        raise HTTPException(status_code=409, detail="Resume your paused plan before confirming meals.")
    if is_meal_locked(slot.meal_date) or slot.state in {"locked", "delivered"}:
        raise HTTPException(status_code=409, detail="Cut-off (9:00 PM IST previous day) has passed; meal is locked.")

    if slot.state == "confirmed":
        return {
            "meal_slot_id": slot.id,
            "state": "confirmed",
            "credit_reversed_paise": 0,
            "credit_balance_paise": user.credit_balance_paise,
            "idempotent_replay": True,
            "message": "Already confirmed.",
        }

    was_skipped = slot.state == "skipped"
    reversed_paise = 0
    slot.state = "confirmed"

    if was_skipped:
        reversed_paise = slot.paid_price_paise
        user.credit_balance_paise = max(0, user.credit_balance_paise - reversed_paise)
        db.add(CreditLedger(
            id=f"led_{uuid.uuid4().hex[:10]}",
            user_id=user.id,
            meal_slot_id=slot.id,
            event_type="skip_reversal",
            amount_paise=-reversed_paise,
            idempotency_key=f"skip-rev:{slot.id}:{idempotency_key or uuid.uuid4().hex[:6]}",
            note=f"Skip undone before cut-off for {slot.meal_type} on {slot.meal_date.isoformat()}",
        ))

    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="meal_confirmed",
        aggregate_id=slot.id,
        payload_json=json.dumps({
            "kitchen_id": slot.kitchen_id,
            "user_id": user.id,
            "meal_slot_id": slot.id,
            "meal_date": slot.meal_date.isoformat(),
            "meal_type": slot.meal_type,
            "is_nonveg": slot.is_nonveg,
            "amount_paise": -reversed_paise if was_skipped else 0,
        }),
    ))
    db.commit()

    updates = process_pending_outbox(db)
    for fc in updates:
        await broadcaster.broadcast(fc["kitchen_id"], fc)

    return {
        "meal_slot_id": slot.id,
        "state": "confirmed",
        "credit_reversed_paise": reversed_paise,
        "credit_balance_paise": user.credit_balance_paise,
        "idempotent_replay": False,
        "message": "Confirmed! Skip credit reversed." if was_skipped else "Tomorrow's meal confirmed!",
    }


@router.post("/subscriptions/{sub_id}/pause")
async def pause_subscription(sub_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sub = db.get(Subscription, sub_id)
    if not sub or sub.user_id != user.id:
        raise HTTPException(status_code=404, detail="Subscription not found")
    if sub.status == "paused":
        return {"status": "paused", "end_date": sub.end_date.isoformat(), "paused_days": sub.paused_days}

    slots = list(db.scalars(select(MealSlot).where(MealSlot.subscription_id == sub.id)).all())
    unlocked_dates, new_end = compute_pause_extension(sub.end_date, [s.meal_date for s in slots])
    unlocked_set = set(unlocked_dates)
    for s in slots:
        if s.meal_date in unlocked_set and s.state in {"scheduled", "confirmed"}:
            s.state = "paused"
    sub.status = "paused"
    sub.paused_days += len(unlocked_dates)
    sub.end_date = new_end
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="meal_paused",
        aggregate_id=sub.id,
        payload_json=json.dumps({
            "kitchen_id": sub.kitchen_id,
            "user_id": user.id,
            "meal_date": tomorrow_ist().isoformat(),
            "paused_days_added": len(unlocked_dates),
        }),
    ))
    db.commit()
    updates = process_pending_outbox(db)
    for fc in updates:
        await broadcaster.broadcast(fc["kitchen_id"], fc)
    return {
        "status": "paused",
        "paused_days_added": len(unlocked_dates),
        "paused_days": sub.paused_days,
        "end_date": sub.end_date.isoformat(),
    }


@router.post("/subscriptions/{sub_id}/resume")
async def resume_subscription(sub_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sub = db.get(Subscription, sub_id)
    if not sub or sub.user_id != user.id:
        raise HTTPException(status_code=404, detail="Subscription not found")
    if sub.status == "active":
        return {"status": "active", "end_date": sub.end_date.isoformat()}
    slots = list(db.scalars(select(MealSlot).where(MealSlot.subscription_id == sub.id, MealSlot.state == "paused")).all())
    for s in slots:
        s.state = "scheduled"
    sub.status = "active"
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="meal_resumed",
        aggregate_id=sub.id,
        payload_json=json.dumps({
            "kitchen_id": sub.kitchen_id,
            "user_id": user.id,
            "meal_date": tomorrow_ist().isoformat(),
        }),
    ))
    db.commit()
    updates = process_pending_outbox(db)
    for fc in updates:
        await broadcaster.broadcast(fc["kitchen_id"], fc)
    return {"status": "active", "end_date": sub.end_date.isoformat()}


@router.post("/meals/{slot_id}/rate")
def rate_meal(slot_id: str, body: RatingRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not (1 <= body.rating <= 5):
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")
    slot = db.get(MealSlot, slot_id)
    if not slot or slot.user_id != user.id:
        raise HTTPException(status_code=404, detail="Meal slot not found")
    slot.rating = body.rating
    slot.rating_comment = body.comment.strip()[:500]
    kitchen = db.get(Kitchen, slot.kitchen_id)
    if kitchen:
        total = kitchen.total_ratings + 1
        kitchen.avg_rating = round(((kitchen.avg_rating * kitchen.total_ratings) + body.rating) / total, 2)
        kitchen.total_ratings = total
    mongo_store.add_review(slot.kitchen_id, {
        "user_id": user.id,
        "user_name": user.full_name,
        "rating": body.rating,
        "comment": body.comment.strip()[:500] or "Rated from My Meal Pass",
        "dish_name": slot.dish_name,
    })
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="review_added",
        aggregate_id=slot.kitchen_id,
        payload_json=json.dumps({"kitchen_id": slot.kitchen_id, "rating": body.rating}),
    ))
    db.commit()
    process_pending_outbox(db)
    return {"meal_slot_id": slot.id, "rating": slot.rating, "comment": slot.rating_comment}


@router.post("/meals/{slot_id}/note")
def save_meal_note(slot_id: str, body: MealNoteRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    slot = db.get(MealSlot, slot_id)
    if not slot or slot.user_id != user.id:
        raise HTTPException(status_code=404, detail="Meal slot not found")
    clean = body.note.strip()[:120]
    if clean:
        redis_store.set_ex(f"meal_note:{slot.id}", clean, 86400 * 14)
    else:
        redis_store.delete(f"meal_note:{slot.id}")
    return {"meal_slot_id": slot.id, "note_to_kitchen": clean}


@router.post("/complaints")
def create_complaint(body: ComplaintRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not body.description.strip():
        raise HTTPException(status_code=400, detail="Please describe the issue.")
    comp = Complaint(
        id=f"cmp_{uuid.uuid4().hex[:10]}",
        user_id=user.id,
        kitchen_id=body.kitchen_id,
        meal_slot_id=body.meal_slot_id,
        category=body.category,
        description=body.description.strip()[:600],
        status="open",
        refund_paise=0,
    )
    db.add(comp)
    db.commit()
    return {"complaint_id": comp.id, "status": comp.status}
