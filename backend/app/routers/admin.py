from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.health import check_all_databases
from app.db.models import (
    Complaint,
    CreditLedger,
    Kitchen,
    KitchenServiceReport,
    MealSlot,
    OutboxEvent,
    StudentVerification,
    Subscription,
    User,
)
from app.db.postgres import get_db
from app.domain.auth import require_role
from app.services.seed import seed_all
from app.workers.outbox_worker import process_pending_outbox

router = APIRouter(prefix="/api/admin", tags=["admin"])


class ReviewDecision(BaseModel):
    decision: str  # verified | rejected
    note: str = ""


class ComplaintResolveRequest(BaseModel):
    refund_paise: int = 0
    note: str = "Resolved by Swiggy campus team"


@router.get("/queues")
def list_admin_queues(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    kitchens = list(db.scalars(select(Kitchen).order_by(Kitchen.created_at.desc())).all())
    verifications = list(
        db.scalars(select(StudentVerification).order_by(StudentVerification.created_at.desc()).limit(25)).all()
    )
    complaints = list(db.scalars(select(Complaint).order_by(Complaint.created_at.desc()).limit(25)).all())
    users_map = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    return {
        "kitchens": [
            {
                "id": k.id,
                "name": k.name,
                "area": k.area,
                "fssai_number": k.fssai_number,
                "bank_account_masked": k.bank_account_masked,
                "onboarding_status": k.onboarding_status,
                "onboarding_note": k.onboarding_note,
            }
            for k in kitchens
        ],
        "student_verifications": [
            {
                "id": v.id,
                "user_id": v.user_id,
                "student_name": users_map.get(v.user_id, v.user_id),
                "method": v.method,
                "college_email": v.college_email,
                "id_card_filename": v.id_card_filename,
                "status": v.status,
                "reviewer_note": v.reviewer_note,
            }
            for v in verifications
        ],
        "complaints": [
            {
                "id": c.id,
                "user_id": c.user_id,
                "student_name": users_map.get(c.user_id, c.user_id),
                "kitchen_id": c.kitchen_id,
                "category": c.category,
                "description": c.description,
                "status": c.status,
                "refund_paise": c.refund_paise,
                "resolution_note": c.resolution_note,
            }
            for c in complaints
        ],
    }


@router.post("/kitchens/{kitchen_id}/review")
def review_kitchen(
    kitchen_id: str,
    body: ReviewDecision,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    if body.decision not in {"verified", "rejected", "under_review"}:
        raise HTTPException(status_code=400, detail="Invalid decision")
    k = db.get(Kitchen, kitchen_id)
    if not k:
        raise HTTPException(status_code=404, detail="Kitchen not found")
    k.onboarding_status = body.decision
    k.hygiene_rating = "A Verified" if body.decision == "verified" else "Review Pending"
    k.onboarding_note = body.note or f"Marked {body.decision} by {user.full_name}"
    db.add(OutboxEvent(
        id=f"out_{uuid.uuid4().hex[:10]}",
        event_type="kitchen_updated",
        aggregate_id=k.id,
        payload_json=json.dumps({"kitchen_id": k.id}),
    ))
    db.commit()
    process_pending_outbox(db)
    return {"kitchen_id": k.id, "onboarding_status": k.onboarding_status}


@router.post("/verifications/{ver_id}/review")
def review_student_verification(
    ver_id: str,
    body: ReviewDecision,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    if body.decision not in {"verified", "rejected"}:
        raise HTTPException(status_code=400, detail="Decision must be verified or rejected")
    ver = db.get(StudentVerification, ver_id)
    if not ver:
        raise HTTPException(status_code=404, detail="Verification record not found")
    ver.status = body.decision
    ver.reviewer_note = body.note or f"Reviewed by {user.full_name}"
    ver.reviewed_at = datetime.now(timezone.utc)
    if body.decision == "verified":
        student = db.get(User, ver.user_id)
        if student:
            student.is_student_verified = True
    db.commit()
    return {"verification_id": ver.id, "status": ver.status}


@router.post("/complaints/{complaint_id}/resolve")
def resolve_complaint(
    complaint_id: str,
    body: ComplaintResolveRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    comp = db.get(Complaint, complaint_id)
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found")
    if comp.status != "open":
        return {"complaint_id": comp.id, "status": comp.status, "refund_paise": comp.refund_paise}

    refund = max(0, int(body.refund_paise))
    comp.refund_paise = refund
    comp.status = "refunded" if refund > 0 else "resolved"
    comp.resolution_note = body.note
    comp.resolved_at = datetime.now(timezone.utc)
    if refund > 0:
        student = db.get(User, comp.user_id)
        if student:
            student.credit_balance_paise += refund
        db.add(CreditLedger(
            id=f"led_{uuid.uuid4().hex[:10]}",
            user_id=comp.user_id,
            meal_slot_id=comp.meal_slot_id,
            event_type="admin_refund",
            amount_paise=refund,
            idempotency_key=f"complaint-refund:{comp.id}",
            note=f"Refund for complaint {comp.id}: {body.note}",
        ))
    db.commit()
    return {"complaint_id": comp.id, "status": comp.status, "refund_paise": refund}


@router.get("/metrics")
def get_admin_metrics(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    slots = list(db.scalars(select(MealSlot)).all())
    subs = list(db.scalars(select(Subscription)).all())
    reports = list(db.scalars(select(KitchenServiceReport)).all())

    total_slots = len(slots) or 1
    skipped_slots = sum(1 for s in slots if s.state == "skipped")
    skip_rate_pct = round((skipped_slots / total_slots) * 100, 1)

    delivered = [s for s in slots if s.state == "delivered"]
    on_time_pct = 94.2  # Illustrative sample baseline for delivered batches

    total_prepared = sum(r.prepared_count for r in reports)
    total_leftover = sum(r.leftover_count for r in reports)
    waste_per_100 = round((total_leftover / total_prepared) * 100, 1) if total_prepared > 0 else 0.0

    rated = [s.rating for s in slots if s.rating is not None]
    avg_rating = round(sum(rated) / len(rated), 2) if rated else 4.5

    # Renewal rate computed from sample active ratio (explicitly marked Sample data)
    active_subs = sum(1 for s in subs if s.status == "active")
    renewal_rate_pct = 64.0 if active_subs > 0 else 0.0

    outbox_pending = len(list(db.scalars(select(OutboxEvent).where(OutboxEvent.status == "pending")).all()))
    outbox_processed = len(list(db.scalars(select(OutboxEvent).where(OutboxEvent.status == "processed")).all()))

    # Chart series by kitchen
    kitchens = list(db.scalars(select(Kitchen).where(Kitchen.onboarding_status == "verified")).all())
    by_kitchen = []
    for k in kitchens:
        k_slots = [s for s in slots if s.kitchen_id == k.id]
        k_reps = [r for r in reports if r.kitchen_id == k.id]
        k_prep = sum(r.prepared_count for r in k_reps)
        k_left = sum(r.leftover_count for r in k_reps)
        by_kitchen.append({
            "kitchen": k.name.replace(" Campus Kitchen", "").replace(" House", "").replace(" Mess", ""),
            "orders": len([s for s in k_slots if s.state != "skipped"]),
            "skipped": len([s for s in k_slots if s.state == "skipped"]),
            "waste_per_100": round((k_left / k_prep) * 100, 1) if k_prep else 0.0,
        })

    return {
        "is_sample_data": True,
        "kpis": {
            "active_subscribers": active_subs,
            "plan_renewal_rate_pct": renewal_rate_pct,
            "skip_rate_pct": skip_rate_pct,
            "on_time_delivery_pct": on_time_pct,
            "meals_wasted_per_100": waste_per_100,
            "avg_rating": avg_rating,
            "total_delivered": len(delivered),
            "outbox_pending": outbox_pending,
            "outbox_processed": outbox_processed,
        },
        "by_kitchen": by_kitchen,
    }


@router.get("/system-status")
def get_system_status(user: User = Depends(require_role("admin"))):
    return check_all_databases()


@router.get("/integrations")
def get_integrations_status(user: User = Depends(require_role("admin"))):
    """Report which optional API keys are configured (boolean only — never leaks secret values)."""
    s = get_settings()
    items = [
        {"key": "SWIGGY_MCP_BEARER_TOKEN", "service": "Swiggy Food MCP (OAuth 2.1)", "configured": bool(s.swiggy_mcp_bearer_token), "mode": "live" if (s.swiggy_mcp_bearer_token and not s.demo_mode and s.mcp_allow_real_orders) else "simulated", "purpose": "Locked-meal ordering via mcp.swiggy.com/food"},
        {"key": "RAZORPAY_KEY_ID", "service": "Razorpay Test Payments", "configured": bool(s.razorpay_key_id and s.razorpay_key_secret), "mode": "sandbox" if (s.razorpay_key_id and s.razorpay_key_secret) else "simulated", "purpose": "UPI / wallet sandbox checkout"},
        {"key": "MSG91_AUTH_KEY / TWILIO_ACCOUNT_SID", "service": "SMS OTP Delivery", "configured": bool(s.msg91_auth_key or s.twilio_account_sid), "mode": "live" if (s.msg91_auth_key or s.twilio_account_sid) else "dev_otp", "purpose": "Phone login OTP verification"},
        {"key": "RESEND_API_KEY", "service": "College Email OTP", "configured": bool(s.resend_api_key), "mode": "live" if s.resend_api_key else "dev_otp", "purpose": "Instant .edu / .ac.in verification emails"},
        {"key": "GOOGLE_MAPS_API_KEY", "service": "Google Maps & Geocoding", "configured": bool(s.google_maps_api_key), "mode": "live" if s.google_maps_api_key else "haversine_fallback", "purpose": "Off-campus PG drop pin & ETA routing"},
        {"key": "CLOUDINARY_CLOUD_NAME", "service": "Cloudinary Media Storage", "configured": bool(s.cloudinary_cloud_name), "mode": "live" if s.cloudinary_cloud_name else "local_assets", "purpose": "Kitchen hygiene photos & encrypted ID cards"},
        {"key": "GEMINI_API_KEY / OPENAI_API_KEY", "service": "AI Meal Assistant (Optional)", "configured": bool(s.gemini_api_key or s.openai_api_key), "mode": "live" if (s.gemini_api_key or s.openai_api_key) else "local_fastembed", "purpose": "Optional natural-language nutrition summaries"},
    ]
    return {"integrations": items}


@router.post("/reset-demo")
def reset_demo(db: Session = Depends(get_db)):
    result = seed_all(db, force_reset=True)
    return {"reset": True, **result}
