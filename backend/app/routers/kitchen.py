from __future__ import annotations

import json
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.cassandra_store import cassandra_store
from app.db.models import Kitchen, KitchenServiceReport, MealSlot, OutboxEvent, User
from app.db.mongo_store import mongo_store
from app.db.postgres import get_db
from app.domain.auth import require_role
from app.domain.cutoff import tomorrow_ist
from app.domain.forecasting import build_forecast_from_db, get_forecast
from app.workers.outbox_worker import process_pending_outbox

router = APIRouter(prefix="/api/kitchen", tags=["kitchen"])


class KitchenOnboardingRequest(BaseModel):
    name: str
    tagline: str = "Fresh homestyle campus meals"
    area: str
    is_pure_veg: bool = False
    fssai_number: str
    gstin: str | None = None
    bank_account_last4: str = "4321"
    bank_ifsc_prefix: str = "SBIN000"
    cuisine_tags: list[str] = ["Homestyle"]
    document_names: list[str] = ["fssai_licence.pdf"]


class WeeklyMenuUpdateRequest(BaseModel):
    days: list[dict]


class ServiceReportRequest(BaseModel):
    meal_date: str | None = None
    meal_type: str = "lunch"
    prepared_count: int
    leftover_count: int
    notes: str = ""


@router.get("/mine")
def get_my_kitchens(user: User = Depends(require_role("kitchen", "admin")), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(Kitchen).order_by(Kitchen.created_at.asc())).all())
    out = []
    for k in rows:
        out.append({
            "id": k.id,
            "name": k.name,
            "tagline": k.tagline,
            "area": k.area,
            "is_pure_veg": k.is_pure_veg,
            "hygiene_rating": k.hygiene_rating,
            "avg_rating": k.avg_rating,
            "total_ratings": k.total_ratings,
            "fssai_number": k.fssai_number,
            "gstin": k.gstin,
            "bank_account_masked": k.bank_account_masked,
            "bank_ifsc_masked": k.bank_ifsc_masked,
            "onboarding_status": k.onboarding_status,
            "onboarding_note": k.onboarding_note,
        })
    return {"kitchens": out}


@router.post("/onboard")
def onboard_kitchen(
    body: KitchenOnboardingRequest,
    user: User = Depends(require_role("kitchen", "admin")),
    db: Session = Depends(get_db),
):
    if len(body.fssai_number.strip()) < 10:
        raise HTTPException(status_code=400, detail="Enter a valid FSSAI licence number (demo: 14 digits).")
    last4 = "".join(ch for ch in body.bank_account_last4 if ch.isdigit())[-4:].zfill(4)
    kid = f"kit_{uuid.uuid4().hex[:8]}"
    kitchen = Kitchen(
        id=kid,
        owner_user_id=user.id,
        name=body.name.strip()[:140],
        tagline=body.tagline.strip()[:220],
        area=body.area.strip()[:120],
        latitude=9.0942,
        longitude=76.4905,
        distance_km=0.8,
        is_pure_veg=body.is_pure_veg,
        hygiene_rating="Review Pending",
        avg_rating=0.0,
        total_ratings=0,
        fssai_number=body.fssai_number.strip()[:32],
        gstin=body.gstin.strip()[:24] if body.gstin else None,
        bank_account_masked=f"XXXX-XXXX-{last4}",
        bank_ifsc_masked=f"{body.bank_ifsc_prefix[:7].upper()}XXXX",
        onboarding_status="under_review",
        onboarding_note="Submitted for Swiggy campus review (masked demo bank details only).",
    )
    db.add(kitchen)
    mongo_store.upsert_profile(kid, {
        "photos": [{"label": "Uploaded kitchen photo (demo)", "tone": "orange"}],
        "hygiene_notes": "Pending physical hygiene inspection.",
        "cuisine_tags": body.cuisine_tags,
        "documents": [{"name": n, "status": "under_review"} for n in body.document_names],
    })
    mongo_store.upsert_weekly_menu(kid, [
        {"day": "Mon", "breakfast": {"veg": "Idli-sambar", "tags": ["south indian"]}, "lunch": {"veg": "Homestyle veg meal", "tags": ["comfort"]}, "dinner": {"veg": "Dal & rotis", "tags": ["comfort"]}}
    ])
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="kitchen_updated",
        aggregate_id=kid,
        payload_json=json.dumps({"kitchen_id": kid}),
    ))
    db.commit()
    process_pending_outbox(db)
    return {"kitchen_id": kid, "onboarding_status": kitchen.onboarding_status}


@router.get("/{kitchen_id}/forecast")
def get_kitchen_forecast(
    kitchen_id: str,
    meal_date: str | None = Query(default=None),
    rebuild: bool = Query(default=False),
    user: User = Depends(require_role("kitchen", "admin")),
    db: Session = Depends(get_db),
):
    d = date.fromisoformat(meal_date) if meal_date else tomorrow_ist()
    fc = get_forecast(db, kitchen_id, d, force_rebuild=rebuild)
    events = cassandra_store.get_kitchen_day_events(kitchen_id, d.isoformat(), limit=15)
    return {**fc, "recent_events": events}


@router.post("/{kitchen_id}/forecast/rebuild")
def rebuild_forecast(kitchen_id: str, user: User = Depends(require_role("kitchen", "admin")), db: Session = Depends(get_db)):
    fc = build_forecast_from_db(db, kitchen_id, tomorrow_ist())
    return {"rebuilt_from": "postgresql", "forecast": fc}


@router.get("/{kitchen_id}/menu")
def get_kitchen_menu(kitchen_id: str, user: User = Depends(require_role("kitchen", "admin"))):
    return mongo_store.get_weekly_menu(kitchen_id)


@router.put("/{kitchen_id}/menu")
def update_kitchen_menu(
    kitchen_id: str,
    body: WeeklyMenuUpdateRequest,
    user: User = Depends(require_role("kitchen", "admin")),
    db: Session = Depends(get_db),
):
    k = db.get(Kitchen, kitchen_id)
    if not k:
        raise HTTPException(status_code=404, detail="Kitchen not found")
    mongo_store.upsert_weekly_menu(kitchen_id, body.days)
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="menu_updated",
        aggregate_id=kitchen_id,
        payload_json=json.dumps({"kitchen_id": kitchen_id}),
    ))
    db.commit()
    process_pending_outbox(db)
    return {"kitchen_id": kitchen_id, "days_updated": len(body.days)}


@router.post("/{kitchen_id}/service-report")
def submit_service_report(
    kitchen_id: str,
    body: ServiceReportRequest,
    user: User = Depends(require_role("kitchen", "admin")),
    db: Session = Depends(get_db),
):
    if body.prepared_count < 0 or body.leftover_count < 0 or body.leftover_count > body.prepared_count:
        raise HTTPException(status_code=400, detail="Leftover count must be between 0 and prepared count.")
    mdate = date.fromisoformat(body.meal_date) if body.meal_date else tomorrow_ist()
    existing = db.scalar(
        select(KitchenServiceReport).where(
            KitchenServiceReport.kitchen_id == kitchen_id,
            KitchenServiceReport.meal_date == mdate,
            KitchenServiceReport.meal_type == body.meal_type,
        )
    )
    if existing:
        existing.prepared_count = body.prepared_count
        existing.leftover_count = body.leftover_count
        existing.notes = body.notes
    else:
        db.add(KitchenServiceReport(
            id=f"rep_{uuid.uuid4().hex[:10]}",
            kitchen_id=kitchen_id,
            meal_date=mdate,
            meal_type=body.meal_type,
            prepared_count=body.prepared_count,
            leftover_count=body.leftover_count,
            notes=body.notes,
        ))
    db.commit()
    waste_per_100 = round((body.leftover_count / body.prepared_count) * 100, 1) if body.prepared_count else 0.0
    return {"meal_date": mdate.isoformat(), "waste_per_100": waste_per_100}


@router.get("/{kitchen_id}/summary")
def get_kitchen_summary(kitchen_id: str, user: User = Depends(require_role("kitchen", "admin")), db: Session = Depends(get_db)):
    k = db.get(Kitchen, kitchen_id)
    if not k:
        raise HTTPException(status_code=404, detail="Kitchen not found")
    slots = list(db.scalars(select(MealSlot).where(MealSlot.kitchen_id == kitchen_id)).all())
    cooked_revenue_paise = sum(s.paid_price_paise for s in slots if s.state in {"confirmed", "scheduled", "locked", "delivered"})
    reports = list(
        db.scalars(
            select(KitchenServiceReport)
            .where(KitchenServiceReport.kitchen_id == kitchen_id)
            .order_by(KitchenServiceReport.meal_date.desc())
            .limit(10)
        ).all()
    )
    return {
        "kitchen_id": kitchen_id,
        "gross_meal_value_paise": cooked_revenue_paise,
        "estimated_partner_payout_paise": int(cooked_revenue_paise * 0.80),  # 20% illustrative platform take
        "avg_rating": k.avg_rating,
        "total_ratings": k.total_ratings,
        "reviews": mongo_store.get_reviews(kitchen_id, limit=10),
        "service_reports": [
            {
                "meal_date": r.meal_date.isoformat(),
                "meal_type": r.meal_type,
                "prepared_count": r.prepared_count,
                "leftover_count": r.leftover_count,
                "notes": r.notes,
            }
            for r in reports
        ],
    }
