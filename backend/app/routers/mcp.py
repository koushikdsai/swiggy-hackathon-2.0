from __future__ import annotations

import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Kitchen, McpActivityLog, MealSlot, User
from app.db.postgres import get_db
from app.db.redis_store import redis_store
from app.domain.auth import get_current_user
from app.mcp.base import LockedMealOrderContext
from app.mcp.mock_provider import MockProvider
from app.mcp.swiggy_provider import SwiggyMcpProvider

router = APIRouter(prefix="/api/mcp", tags=["mcp"])


class RunMcpFlowRequest(BaseModel):
    meal_slot_id: str | None = None
    user_confirmed: bool = False
    provider: str | None = None  # optional override: "mock" | "swiggy"


@router.get("/activity")
def list_mcp_activity(db: Session = Depends(get_db)):
    settings = get_settings()
    logs = list(
        db.scalars(
            select(McpActivityLog).order_by(McpActivityLog.created_at.desc()).limit(40)
        ).all()
    )
    return {
        "active_provider": settings.mcp_provider,
        "swiggy_mcp_endpoint": settings.swiggy_mcp_food_url,
        "real_orders_enabled": bool(settings.mcp_allow_real_orders and not settings.demo_mode),
        "logs": [
            {
                "id": l.id,
                "provider": l.provider,
                "is_simulated": l.is_simulated,
                "meal_slot_id": l.meal_slot_id,
                "tool_name": l.tool_name,
                "request": json.loads(l.request_json),
                "response": json.loads(l.response_json),
                "status": l.status,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }


@router.post("/run-flow")
async def run_mcp_order_flow(
    body: RunMcpFlowRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    slot = db.get(MealSlot, body.meal_slot_id) if body.meal_slot_id else None
    if body.meal_slot_id and not slot:
        raise HTTPException(status_code=404, detail="Meal slot not found")

    if slot:
        kitchen = db.get(Kitchen, slot.kitchen_id)
        saved_note = redis_store.get(f"meal_note:{slot.id}") or "Campus Meal Pass batched lunch"
        ctx = LockedMealOrderContext(
            meal_slot_id=slot.id,
            kitchen_id=slot.kitchen_id,
            kitchen_name=kitchen.name if kitchen else slot.kitchen_id,
            dish_name=slot.dish_name,
            is_nonveg=slot.is_nonveg,
            drop_point=slot.drop_point,
            paid_price_paise=slot.paid_price_paise,
            note_to_restaurant=saved_note,
            user_confirmed=body.user_confirmed,
        )
    else:
        # Demo trigger when no specific subscription slot is passed
        ctx = LockedMealOrderContext(
            meal_slot_id="demo_locked_lunch",
            kitchen_id="kit_annapurna",
            kitchen_name="Annapurna Campus Kitchen",
            dish_name="Rajma chawal, salad & curd",
            is_nonveg=False,
            drop_point=user.drop_point or "Hostel Block A",
            paid_price_paise=6840,
            user_confirmed=body.user_confirmed,
        )

    chosen = (body.provider or settings.mcp_provider).lower()
    provider = SwiggyMcpProvider() if chosen == "swiggy" else MockProvider()
    steps = await provider.run_locked_meal_flow(ctx)

    for st in steps:
        db.add(McpActivityLog(
            id=f"mcp_{uuid.uuid4().hex[:10]}",
            provider=provider.name,
            is_simulated=st.is_simulated,
            meal_slot_id=slot.id if slot else None,
            tool_name=st.tool_name,
            request_json=json.dumps(st.request),
            response_json=json.dumps(st.response),
            status=st.status,
        ))
        if st.tool_name == "place_food_order" and st.status == "ok" and slot:
            oid = (st.response.get("data") or {}).get("orderId")
            if oid:
                slot.mcp_order_id = oid
    db.commit()

    return {
        "provider": provider.name,
        "is_simulated": provider.is_simulated,
        "user_confirmed": body.user_confirmed,
        "steps": [
            {
                "tool_name": s.tool_name,
                "request": s.request,
                "response": s.response,
                "status": s.status,
                "is_simulated": s.is_simulated,
                "notes": s.notes,
            }
            for s in steps
        ],
    }
