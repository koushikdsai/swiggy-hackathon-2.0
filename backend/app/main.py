from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db.health import check_all_databases
from app.db.postgres import SessionLocal, init_db
from app.domain.forecasting import get_forecast
from app.routers import admin, auth, delivery, kitchen, mcp, student
from app.services.seed import seed_all
from app.workers.outbox_worker import broadcaster


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_all(db, force_reset=False)
    finally:
        db.close()
    yield


settings = get_settings()

app = FastAPI(
    title="Campus Meal Pass API",
    version="2.0.0",
    description="Concept prototype backend for Swiggy Food for Thought 2.0 (not an official Swiggy product).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(student.router)
app.include_router(kitchen.router)
app.include_router(delivery.router)
app.include_router(admin.router)
app.include_router(mcp.router)


@app.get("/health", tags=["system"])
@app.get("/api/health", tags=["system"])
def health():
    return check_all_databases()


@app.get("/api/meta", tags=["system"])
def meta():
    return {
        "app": "Campus Meal Pass",
        "concept_disclaimer": "Concept prototype for Swiggy Food for Thought 2.0 — not an official Swiggy product.",
        "campus_name": settings.campus_name,
        "timezone": settings.timezone,
        "cutoff_hour_ist": settings.cutoff_hour_ist,
        "annual_plan_enabled": settings.enable_annual_plan,
        "demo_mode": settings.demo_mode,
        "mcp_provider": settings.mcp_provider,
        "pricing_label": "Sample pricing",
    }


@app.websocket("/ws/forecast/{kitchen_id}")
async def ws_forecast(websocket: WebSocket, kitchen_id: str):
    await broadcaster.connect(kitchen_id, websocket)
    # Push initial snapshot immediately upon connect
    db = SessionLocal()
    try:
        if kitchen_id != "*":
            await websocket.send_json(get_forecast(db, kitchen_id))
    finally:
        db.close()

    try:
        while True:
            # Keep socket alive; client pings optionally
            await websocket.receive_text()
    except WebSocketDisconnect:
        broadcaster.disconnect(kitchen_id, websocket)
    except Exception:
        broadcaster.disconnect(kitchen_id, websocket)
