import os
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_cmp_flow.db"
os.environ["DEMO_MODE"] = "true"
os.environ["MCP_PROVIDER"] = "mock"

from app.db.postgres import Base, SessionLocal, engine
from app.main import app
from app.services.seed import seed_all


def test_end_to_end_roles_forecast_search_mcp_and_health():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_all(db, force_reset=True)
    finally:
        db.close()

    client = TestClient(app)

    # 1. Health reports all 6 databases
    h = client.get("/health").json()
    assert len(h["databases"]) == 6
    assert {d["name"] for d in h["databases"]} == {"PostgreSQL", "MongoDB", "Redis", "Elasticsearch", "Cassandra", "Qdrant"}

    # 2. Student verified-only listing (4 verified, pending hidden!) + semantic search
    st_login = client.post("/api/auth/demo-login", json={"role": "student"}).json()
    st_h = {"Authorization": f"Bearer {st_login['token']}"}
    kitchens = client.get("/api/student/kitchens", headers=st_h).json()["kitchens"]
    assert len(kitchens) == 4
    assert all("Pending" not in k["name"] for k in kitchens)

    recs = client.get("/api/student/recommendations?q=something+light+and+South+Indian&veg_only=true", headers=st_h).json()
    assert len(recs["items"]) > 0
    assert all(not r["is_nonveg"] for r in recs["items"])

    # 3. Kitchen live forecast drops by 1 when student skips next modifiable lunch
    kt_login = client.post("/api/auth/demo-login", json={"role": "kitchen"}).json()
    kt_h = {"Authorization": f"Bearer {kt_login['token']}"}

    co = client.post(
        "/api/student/checkout",
        json={
            "kitchen_id": "kit_annapurna",
            "duration_key": "7d",
            "meal_types": ["lunch"],
            "is_nonveg": False,
            "drop_point": "Hostel Block A",
            "time_slot": "12:30 - 01:30 PM",
            "payment_method": "WALLET_MOCK",
        },
        headers=st_h,
    )
    assert co.status_code == 200
    target_date = co.json()["start_date"]
    after_co_fc = client.get(f"/api/kitchen/kit_annapurna/forecast?meal_date={target_date}", headers=kt_h).json()

    mp = client.get("/api/student/pass", headers=st_h).json()
    slot_id = mp["meal_slots"][0]["id"]
    sk = client.post(f"/api/student/meals/{slot_id}/skip", headers=st_h)
    assert sk.status_code == 200
    after_skip_fc = client.get(f"/api/kitchen/kit_annapurna/forecast?meal_date={target_date}", headers=kt_h).json()
    assert after_skip_fc["by_meal"]["lunch"]["to_cook"] == after_co_fc["by_meal"]["lunch"]["to_cook"] - 1
    assert after_skip_fc["by_meal"]["lunch"]["skipped"] == after_co_fc["by_meal"]["lunch"]["skipped"] + 1

    # 4. MCP safety gate requires explicit confirmation before place_food_order
    mcp_gated = client.post("/api/mcp/run-flow", json={"meal_slot_id": slot_id, "user_confirmed": False}, headers=st_h).json()
    assert mcp_gated["steps"][-1]["tool_name"] == "place_food_order"
    assert mcp_gated["steps"][-1]["status"] == "awaiting_confirmation"

    mcp_ok = client.post("/api/mcp/run-flow", json={"meal_slot_id": slot_id, "user_confirmed": True}, headers=st_h).json()
    assert mcp_ok["is_simulated"] is True
    assert [s["tool_name"] for s in mcp_ok["steps"]] == [
        "get_addresses",
        "search_menu",
        "update_food_cart",
        "get_food_cart",
        "apply_food_coupon",
        "get_payment_options",
        "place_food_order",
        "track_food_order",
    ]

    # 5. Admin metrics, integrations & system status
    ad_login = client.post("/api/auth/demo-login", json={"role": "admin"}).json()
    ad_h = {"Authorization": f"Bearer {ad_login['token']}"}
    metrics = client.get("/api/admin/metrics", headers=ad_h).json()
    assert metrics["kpis"]["active_subscribers"] >= 140
    sys_status = client.get("/api/admin/system-status", headers=ad_h).json()
    assert len(sys_status["databases"]) == 6
    integ = client.get("/api/admin/integrations", headers=ad_h).json()
    assert len(integ["integrations"]) == 7
    assert all("secret" not in str(i).lower() for i in integ["integrations"])

    # 6. Meal note persisted and forwarded cleanly
    note_res = client.post(f"/api/student/meals/{slot_id}/note", json={"note": "Less spicy"}, headers=st_h)
    assert note_res.status_code == 200
    assert note_res.json()["note_to_kitchen"] == "Less spicy"
