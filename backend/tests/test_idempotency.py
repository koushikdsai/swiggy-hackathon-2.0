import os
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_cmp_idem.db"
os.environ["DEMO_MODE"] = "true"
os.environ["MCP_PROVIDER"] = "mock"

from app.db.postgres import Base, SessionLocal, engine
from app.main import app
from app.services.seed import seed_all


def _fresh_client() -> TestClient:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_all(db, force_reset=True)
    finally:
        db.close()
    return TestClient(app)


def test_double_skip_never_double_credits_and_undo_restores_exact_paid():
    client = _fresh_client()

    # One-click student login + email OTP verify for 10% student pricing
    login = client.post("/api/auth/demo-login", json={"role": "student"}).json()
    headers = {"Authorization": f"Bearer {login['token']}"}

    otp_resp = client.post("/api/auth/student/email/send", json={"email": "aarav@am.students.amrita.edu"}, headers=headers)
    assert otp_resp.status_code == 200
    dev_otp = otp_resp.json()["dev_otp"]
    ver = client.post(
        "/api/auth/student/email/verify",
        json={"email": "aarav@am.students.amrita.edu", "code": dev_otp},
        headers=headers,
    )
    assert ver.status_code == 200
    assert ver.json()["user"]["is_student_verified"] is True

    # Checkout 15-day Veg Lunch+Dinner at Annapurna => Rs 68.40 (6840 paise) per meal
    co = client.post(
        "/api/student/checkout",
        json={
            "kitchen_id": "kit_annapurna",
            "duration_key": "15d",
            "meal_types": ["lunch", "dinner"],
            "is_nonveg": False,
            "drop_point": "Hostel Block A",
            "time_slot": "12:30 - 01:30 PM",
            "payment_method": "UPI_MOCK",
        },
        headers=headers,
    )
    assert co.status_code == 200
    assert co.json()["total_plan_value_paise"] == 205200

    # Pick next modifiable lunch slot (tomorrow before 9 PM IST, day-after-tomorrow past 9 PM IST)
    mp = client.get("/api/student/pass", headers=headers).json()
    target_date = mp["next_modifiable_date"]
    lunch_slot = next(s for s in mp["meal_slots"] if s["meal_type"] == "lunch" and s["meal_date"] == target_date)
    assert lunch_slot["paid_price_paise"] == 6840
    assert lunch_slot["list_price_paise"] == 8000

    # First skip => credits EXACT paid price (6840 paise, NOT 8000)
    s1 = client.post(f"/api/student/meals/{lunch_slot['id']}/skip", headers={**headers, "Idempotency-Key": "k1"})
    assert s1.status_code == 200
    assert s1.json()["credit_added_paise"] == 6840
    assert s1.json()["credit_balance_paise"] == 6840
    assert s1.json()["idempotent_replay"] is False

    # Double skip => zero extra credit!
    s2 = client.post(f"/api/student/meals/{lunch_slot['id']}/skip", headers={**headers, "Idempotency-Key": "k2"})
    assert s2.status_code == 200
    assert s2.json()["credit_added_paise"] == 0
    assert s2.json()["credit_balance_paise"] == 6840
    assert s2.json()["idempotent_replay"] is True

    # Undo skip via confirm before cut-off => reverses 6840 paise back to 0
    c1 = client.post(f"/api/student/meals/{lunch_slot['id']}/confirm", headers=headers)
    assert c1.status_code == 200
    assert c1.json()["credit_reversed_paise"] == 6840
    assert c1.json()["credit_balance_paise"] == 0
