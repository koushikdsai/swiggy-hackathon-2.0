"""Seed script & in-app reset logic for Campus Meal Pass.
Creates:
- 4 verified Indian cloud kitchens + 1 pending kitchen
- Full 7 days x 3 meals weekly menus & reviews in MongoDB (or fallback)
- Search & vector embeddings in Elasticsearch & Qdrant (or fallback)
- 4 demo role login accounts (Student, Kitchen Partner, Delivery Partner, Admin)
- ~140 sample subscribers with realistic tomorrow meal slots ("Sample data")
- Historical service reports (prepared vs leftover) & sample complaints for Admin metrics
"""
from __future__ import annotations

import json
import random
import uuid
from datetime import date, timedelta
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.cassandra_store import cassandra_store
from app.db.elastic_store import elastic_store
from app.db.models import (
    Complaint,
    CreditLedger,
    Kitchen,
    KitchenServiceReport,
    McpActivityLog,
    MealSlot,
    OutboxEvent,
    Payment,
    StudentVerification,
    Subscription,
    User,
)
from app.db.mongo_store import mongo_store
from app.db.qdrant_store import qdrant_store
from app.db.redis_store import redis_store
from app.domain.cutoff import today_ist, tomorrow_ist
from app.domain.forecasting import build_forecast_from_db
from app.domain.pricing import MEAL_SLOTS_DEFAULT, meal_paid_price_paise, quote_plan
from app.workers.outbox_worker import index_kitchen_everywhere

DEMO_USERS = {
    "student": {
        "id": "usr_student_aarav",
        "phone": "9876543210",
        "full_name": "Aarav Sharma",
        "role": "student",
        "email": "aarav@am.students.amrita.edu",
        "is_student_verified": False,
        "drop_point": "Hostel Block A",
    },
    "kitchen": {
        "id": "usr_kitchen_vikram",
        "phone": "9876500002",
        "full_name": "Chef Vikram Nair",
        "role": "kitchen",
        "email": "vikram@annapurnakitchen.in",
        "is_student_verified": False,
        "drop_point": "Campus Kitchen Hub",
    },
    "delivery": {
        "id": "usr_delivery_ravi",
        "phone": "9876500003",
        "full_name": "Ravi Kumar",
        "role": "delivery",
        "email": "ravi.fleet@swiggycampus.demo",
        "is_student_verified": False,
        "drop_point": "Hostel Block A",
    },
    "admin": {
        "id": "usr_admin_meera",
        "phone": "9876500004",
        "full_name": "Meera Krishnan",
        "role": "admin",
        "email": "campus.ops@swiggy.demo",
        "is_student_verified": False,
        "drop_point": "Campus Ops Desk",
    },
}

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

KITCHEN_SEEDS = [
    {
        "id": "kit_annapurna",
        "owner_user_id": "usr_kitchen_vikram",
        "name": "Annapurna Campus Kitchen",
        "tagline": "Homestyle Kerala & North Indian tiffins cooked fresh daily",
        "area": "Clappana Road (near Main Gate)",
        "latitude": 9.0951,
        "longitude": 76.4940,
        "distance_km": 0.4,
        "is_pure_veg": False,
        "hygiene_rating": "A+ Verified",
        "avg_rating": 4.6,
        "total_ratings": 184,
        "fssai_number": "11324001000421",
        "gstin": "32AAACA1234A1Z5",
        "bank_account_masked": "XXXX-XXXX-4821",
        "bank_ifsc_masked": "SBIN000412X",
        "onboarding_status": "verified",
        "cuisine_tags": ["South Indian", "North Indian", "Homestyle", "Light"],
        "photos": [
            {"label": "Steel tiffin prep line", "tone": "amber"},
            {"label": "Fresh dal & rice station", "tone": "orange"},
        ],
        "hygiene_notes": "Audited weekly. Stainless steel steam kitchen, temperature logs verified.",
        "menu": [
            {"day": "Mon", "breakfast": {"veg": "Idli-sambar & coconut chutney", "nonveg": "Appam & egg roast", "tags": ["light", "south indian", "steamed"]}, "lunch": {"veg": "Rajma chawal, salad & curd", "nonveg": "Homestyle chicken curry & rice", "tags": ["comfort", "protein"]}, "dinner": {"veg": "Paneer butter masala & 3 rotis", "nonveg": "Pepper chicken & 3 rotis", "tags": ["comfort", "spicy"]}},
            {"day": "Tue", "breakfast": {"veg": "Masala dosa & sambar", "nonveg": "Dosa & egg bhurji", "tags": ["south indian", "crispy"]}, "lunch": {"veg": "Kerala meals, avial & sambar", "nonveg": "Kerala fish curry meals", "tags": ["south indian", "light"]}, "dinner": {"veg": "Dal makhani & jeera rice", "nonveg": "Egg curry & jeera rice", "tags": ["comfort"]}},
            {"day": "Wed", "breakfast": {"veg": "Kanda poha & ginger chai", "nonveg": "Bread omelette & poha", "tags": ["light", "breakfast"]}, "lunch": {"veg": "Chole masala, rice & raita", "nonveg": "Chicken curry & jeera rice", "tags": ["protein", "spicy"]}, "dinner": {"veg": "Veg pulao & kadhi pakora", "nonveg": "Chicken dum biryani & raita", "tags": ["biryani", "spicy"]}},
            {"day": "Thu", "breakfast": {"veg": "Rava upma & chutney", "nonveg": "Puttu & egg roast", "tags": ["light", "south indian"]}, "lunch": {"veg": "Palak paneer, dal & 3 rotis", "nonveg": "Butter chicken & 3 rotis", "tags": ["protein", "comfort"]}, "dinner": {"veg": "Mixed veg curry & chapathi", "nonveg": "Malabar chicken roast & chapathi", "tags": ["south indian"]}},
            {"day": "Fri", "breakfast": {"veg": "Aloo paratha & curd", "nonveg": "Egg paratha & curd", "tags": ["comfort"]}, "lunch": {"veg": "Veg biryani & raita", "nonveg": "Hyderabadi chicken biryani", "tags": ["biryani", "protein"]}, "dinner": {"veg": "Moong dal khichdi & papad", "nonveg": "Chicken stew & appam", "tags": ["light", "comfort"]}},
            {"day": "Sat", "breakfast": {"veg": "Set dosa & vegetable kurma", "nonveg": "Set dosa & chicken stew", "tags": ["light", "south indian"]}, "lunch": {"veg": "Sambar sadam & curd rice", "nonveg": "Chettinad chicken & rice", "tags": ["south indian", "spicy"]}, "dinner": {"veg": "Kadai paneer & phulkas", "nonveg": "Chicken tikka masala & phulkas", "tags": ["spicy", "protein"]}},
            {"day": "Sun", "breakfast": {"veg": "Ven pongal & vada", "nonveg": "Keema dosa & chutney", "tags": ["south indian", "comfort"]}, "lunch": {"veg": "Special paneer thali & kheer", "nonveg": "Special chicken thali & kheer", "tags": ["special", "protein"]}, "dinner": {"veg": "Lemon rice & dal fry", "nonveg": "Egg fried rice & chilli chicken", "tags": ["light", "south indian"]}},
        ],
    },
    {
        "id": "kit_dakshin",
        "owner_user_id": None,
        "name": "Dakshin Tiffin House",
        "tagline": "Pure-veg light South Indian meals & steamed breakfasts",
        "area": "Kollam-Karunagappally Bypass",
        "latitude": 9.0920,
        "longitude": 76.4895,
        "distance_km": 0.7,
        "is_pure_veg": True,
        "hygiene_rating": "A+ Verified",
        "avg_rating": 4.7,
        "total_ratings": 142,
        "fssai_number": "11324001000812",
        "gstin": "32AAACD5678B1Z2",
        "bank_account_masked": "XXXX-XXXX-7740",
        "bank_ifsc_masked": "HDFC000123X",
        "onboarding_status": "verified",
        "cuisine_tags": ["South Indian", "Pure Veg", "Light", "Kerala"],
        "photos": [
            {"label": "Steamed idli & chutneys", "tone": "green"},
            {"label": "Banana leaf mini-meals", "tone": "teal"},
        ],
        "hygiene_notes": "Pure veg kitchen with zero cross-contamination and RO cooking water.",
        "menu": [
            {"day": "Mon", "breakfast": {"veg": "Soft idli, medu vada & sambar", "tags": ["light", "south indian", "steamed"]}, "lunch": {"veg": "Mini Kerala meals & avial", "tags": ["south indian", "light"]}, "dinner": {"veg": "Ragi dosa & tomato chutney", "tags": ["light", "south indian"]}},
            {"day": "Tue", "breakfast": {"veg": "Puttu & kadala curry", "tags": ["south indian", "protein"]}, "lunch": {"veg": "Rasam rice, poriyal & appalam", "tags": ["light", "south indian"]}, "dinner": {"veg": "Appam & veg stew", "tags": ["light", "south indian"]}},
            {"day": "Wed", "breakfast": {"veg": "Ghee pongal & coconut chutney", "tags": ["south indian", "comfort"]}, "lunch": {"veg": "Curd rice, lemon rice & pickle", "tags": ["light", "south indian"]}, "dinner": {"veg": "Idiyappam & vegetable kurma", "tags": ["light", "steamed"]}},
            {"day": "Thu", "breakfast": {"veg": "Onion uthappam & sambar", "tags": ["south indian"]}, "lunch": {"veg": "Sambar rice & beetroot thoran", "tags": ["light", "south indian"]}, "dinner": {"veg": "Pesarattu dosa & ginger chutney", "tags": ["protein", "light", "south indian"]}},
            {"day": "Fri", "breakfast": {"veg": "Rava idli & sagu", "tags": ["light", "south indian", "steamed"]}, "lunch": {"veg": "Bisibelebath & boondi raita", "tags": ["south indian", "comfort"]}, "dinner": {"veg": "Wheat parotta & veg salna", "tags": ["comfort"]}},
            {"day": "Sat", "breakfast": {"veg": "Semiya upma & chutney", "tags": ["light", "south indian"]}, "lunch": {"veg": "Veg sadya mini box & payasam", "tags": ["special", "south indian"]}, "dinner": {"veg": "Plain dosa & dal tadka", "tags": ["light", "south indian"]}},
            {"day": "Sun", "breakfast": {"veg": "Pathiri & green peas stew", "tags": ["light", "south indian"]}, "lunch": {"veg": "Paneer ghee roast & rice", "tags": ["protein", "south indian"]}, "dinner": {"veg": "Steamed khichdi & curd", "tags": ["light", "comfort"]}},
        ],
    },
    {
        "id": "kit_rasoi",
        "owner_user_id": None,
        "name": "Ghar Ki Rasoi",
        "tagline": "North Indian comfort dabbas, rotis & dal tadka",
        "area": "Vallikkavu Junction",
        "latitude": 9.0972,
        "longitude": 76.4865,
        "distance_km": 1.1,
        "is_pure_veg": False,
        "hygiene_rating": "A Verified",
        "avg_rating": 4.4,
        "total_ratings": 96,
        "fssai_number": "11324001001109",
        "gstin": "32AAACG9876C1Z1",
        "bank_account_masked": "XXXX-XXXX-2204",
        "bank_ifsc_masked": "ICIC000045X",
        "onboarding_status": "verified",
        "cuisine_tags": ["North Indian", "Comfort", "High Protein"],
        "photos": [
            {"label": "Fresh phulka station", "tone": "orange"},
            {"label": "Rajma & dal combos", "tone": "amber"},
        ],
        "hygiene_notes": "Clean FSSAI kitchen inspected this month. Separate veg/non-veg prep zones.",
        "menu": [
            {"day": "Mon", "breakfast": {"veg": "Stuffed gobhi paratha & curd", "nonveg": "Egg bhurji paratha & curd", "tags": ["comfort"]}, "lunch": {"veg": "Dal tadka, jeera rice & 3 rotis", "nonveg": "Dhaba chicken & 3 rotis", "tags": ["comfort", "protein"]}, "dinner": {"veg": "Aloo matar & phulkas", "nonveg": "Egg curry & rice", "tags": ["comfort"]}},
            {"day": "Tue", "breakfast": {"veg": "Poha & roasted peanuts", "nonveg": "Boiled eggs & toast", "tags": ["light", "protein"]}, "lunch": {"veg": "Rajma masala & steamed rice", "nonveg": "Chicken rajma combo bowl", "tags": ["protein", "comfort"]}, "dinner": {"veg": "Matar paneer & chapathi", "nonveg": "Kadai chicken & chapathi", "tags": ["spicy", "protein"]}},
            {"day": "Wed", "breakfast": {"veg": "Methi thepla & pickle", "nonveg": "Omelette pav & chai", "tags": ["light"]}, "lunch": {"veg": "Chana masala & pulao", "nonveg": "Chicken pulao & raita", "tags": ["protein"]}, "dinner": {"veg": "Dal fry & veg khichdi", "nonveg": "Murgh masala & rice", "tags": ["comfort", "light"]}},
            {"day": "Thu", "breakfast": {"veg": "Besan chilla & mint chutney", "nonveg": "Masala omelette & chilla", "tags": ["light", "protein"]}, "lunch": {"veg": "Kadhi pakora & steamed rice", "nonveg": "Chicken curry & rice", "tags": ["comfort"]}, "dinner": {"veg": "Shahi paneer & 3 rotis", "nonveg": "Butter chicken & 3 rotis", "tags": ["protein", "comfort"]}},
            {"day": "Fri", "breakfast": {"veg": "Paneer paratha & curd", "nonveg": "Chicken keema paratha", "tags": ["protein"]}, "lunch": {"veg": "Bhindi fry, dal & rotis", "nonveg": "Pepper chicken & rotis", "tags": ["light", "comfort"]}, "dinner": {"veg": "Veg dum biryani & raita", "nonveg": "Awadhi chicken biryani", "tags": ["biryani", "spicy"]}},
            {"day": "Sat", "breakfast": {"veg": "Daliya upma & fruits", "nonveg": "Scrambled eggs & toast", "tags": ["light"]}, "lunch": {"veg": "Chole bhature / rice box", "nonveg": "Chicken tikka bowl", "tags": ["protein"]}, "dinner": {"veg": "Dal makhani & jeera rice", "nonveg": "Rara chicken & rice", "tags": ["comfort"]}},
            {"day": "Sun", "breakfast": {"veg": "Puri bhaji & halwa", "nonveg": "Egg curry & puri", "tags": ["special"]}, "lunch": {"veg": "North Indian deluxe veg thali", "nonveg": "North Indian chicken thali", "tags": ["special", "protein"]}, "dinner": {"veg": "Yellow dal & veg pulao", "nonveg": "Egg fried rice & soup", "tags": ["light"]}},
        ],
    },
    {
        "id": "kit_millet",
        "owner_user_id": None,
        "name": "GreenBowl Millet Mess",
        "tagline": "Light, high-protein campus bowls & clean homestyle thalis",
        "area": "Beach Road Hostel Lane",
        "latitude": 9.0908,
        "longitude": 76.4932,
        "distance_km": 0.9,
        "is_pure_veg": True,
        "hygiene_rating": "A+ Verified",
        "avg_rating": 4.8,
        "total_ratings": 78,
        "fssai_number": "11324001001532",
        "gstin": "32AAACM3321D1Z9",
        "bank_account_masked": "XXXX-XXXX-9013",
        "bank_ifsc_masked": "UTIB000089X",
        "onboarding_status": "verified",
        "cuisine_tags": ["Healthy", "Light", "Pure Veg", "High Protein"],
        "photos": [
            {"label": "Millet khichdi & sprouts", "tone": "emerald"},
            {"label": "Paneer protein thali", "tone": "green"},
        ],
        "hygiene_notes": "Low-oil cooking, calorie-tagged menu cards, compostable boxes.",
        "menu": [
            {"day": "Mon", "breakfast": {"veg": "Sprouts poha & lemon mint", "tags": ["light", "protein"]}, "lunch": {"veg": "Foxtail millet pulao & raita", "tags": ["light", "healthy"]}, "dinner": {"veg": "Palak dal khichdi & salad", "tags": ["light", "comfort"]}},
            {"day": "Tue", "breakfast": {"veg": "Ragi idli & sambar", "tags": ["light", "south indian", "steamed"]}, "lunch": {"veg": "Grilled paneer salad rice bowl", "tags": ["protein", "light"]}, "dinner": {"veg": "Soya bhurji & 2 multigrain rotis", "tags": ["protein", "light"]}},
            {"day": "Wed", "breakfast": {"veg": "Oats upma & peanut chutney", "tags": ["light", "healthy"]}, "lunch": {"veg": "Chana dal, brown rice & greens", "tags": ["protein", "light"]}, "dinner": {"veg": "Bottle gourd dal & phulkas", "tags": ["light", "comfort"]}},
            {"day": "Thu", "breakfast": {"veg": "Moong chilla & curd", "tags": ["protein", "light"]}, "lunch": {"veg": "Rajma quinoa-rice bowl", "tags": ["protein", "healthy"]}, "dinner": {"veg": "Tofu veg stir-fry & rice", "tags": ["light", "protein"]}},
            {"day": "Fri", "breakfast": {"veg": "Multigrain dosa & tomato chutney", "tags": ["light", "south indian"]}, "lunch": {"veg": "Sweet corn pulao & curd", "tags": ["light"]}, "dinner": {"veg": "Tomato rasam, rice & poriyal", "tags": ["light", "south indian"]}},
            {"day": "Sat", "breakfast": {"veg": "Banana millet pancakes & honey", "tags": ["healthy", "light"]}, "lunch": {"veg": "Paneer tikka millet wrap bowl", "tags": ["protein"]}, "dinner": {"veg": "Mixed dal soup & steamed rice", "tags": ["light", "comfort"]}},
            {"day": "Sun", "breakfast": {"veg": "Idli, sambar & chia curd", "tags": ["light", "south indian", "steamed"]}, "lunch": {"veg": "Protein veg thali & fruit bowl", "tags": ["special", "protein"]}, "dinner": {"veg": "Light curd rice & cucumber salad", "tags": ["light", "south indian"]}},
        ],
    },
    {
        "id": "kit_coastal_pending",
        "owner_user_id": None,
        "name": "Malabar Spice Kitchen (Pending)",
        "tagline": "Authentic coastal curries & fresh appams awaiting review",
        "area": "Azheekal Bridge Road",
        "latitude": 9.0990,
        "longitude": 76.4820,
        "distance_km": 1.6,
        "is_pure_veg": False,
        "hygiene_rating": "Review Pending",
        "avg_rating": 4.5,
        "total_ratings": 0,
        "fssai_number": "11325009004411",
        "gstin": None,
        "bank_account_masked": "XXXX-XXXX-6655",
        "bank_ifsc_masked": "CNRB000312X",
        "onboarding_status": "pending",
        "cuisine_tags": ["Coastal", "Kerala", "South Indian"],
        "photos": [{"label": "Kitchen inspection pending", "tone": "slate"}],
        "hygiene_notes": "Submitted FSSAI licence; awaiting campus ops hygiene audit.",
        "menu": [
            {"day": "Mon", "breakfast": {"veg": "Puttu & kadala", "nonveg": "Appam & egg roast", "tags": ["south indian"]}, "lunch": {"veg": "Veg coastal thali", "nonveg": "Malabar chicken curry", "tags": ["south indian"]}, "dinner": {"veg": "Veg kurma & parotta", "nonveg": "Fish molee & appam", "tags": ["south indian"]}},
        ],
    },
]

SAMPLE_REVIEWS = [
    ("kit_annapurna", "Ananya R.", 5, "Rajma chawal on Mondays feels just like home!"),
    ("kit_annapurna", "Karthik S.", 4, "Consistent portions and hot tiffins at Block A."),
    ("kit_dakshin", "Divya N.", 5, "Super light steamed idlis before my 8 AM lab."),
    ("kit_rasoi", "Rohan V.", 4, "Great rotis — never rubbery even after delivery."),
    ("kit_millet", "Sneha M.", 5, "Best healthy option near campus, zero oil overload."),
]


def _seed_reviews_and_menus() -> None:
    mongo_store.reset_fallback()
    for ks in KITCHEN_SEEDS:
        mongo_store.upsert_profile(ks["id"], {
            "photos": ks["photos"],
            "hygiene_notes": ks["hygiene_notes"],
            "cuisine_tags": ks["cuisine_tags"],
            "documents": [{"name": "fssai_licence.pdf", "status": ks["onboarding_status"]}],
        })
        mongo_store.upsert_weekly_menu(ks["id"], ks["menu"])
    for kid, author, rating, comment in SAMPLE_REVIEWS:
        mongo_store.add_review(kid, {"user_name": author, "rating": rating, "comment": comment})


def seed_all(db: Session, force_reset: bool = False) -> dict:
    existing = db.get(User, DEMO_USERS["student"]["id"])
    if existing and not force_reset:
        # Ensure derived stores are hydrated on server restart
        _seed_reviews_and_menus()
        for k in db.scalars(select(Kitchen)).all():
            index_kitchen_everywhere(db, k)
        for k in db.scalars(select(Kitchen).where(Kitchen.onboarding_status == "verified")).all():
            build_forecast_from_db(db, k.id, tomorrow_ist())
        return {"seeded": False, "message": "Existing database kept; derived indexes hydrated."}

    if force_reset:
        for model in [
            McpActivityLog, OutboxEvent, KitchenServiceReport, Complaint,
            CreditLedger, Payment, MealSlot, Subscription, StudentVerification, Kitchen, User
        ]:
            db.execute(delete(model))
        db.commit()
        redis_store.reset_fallback()
        elastic_store.reset_fallback()
        cassandra_store.reset_fallback()
        qdrant_store.reset_fallback()

    rng = random.Random(42)
    _seed_reviews_and_menus()

    # 1. Demo role accounts
    for u in DEMO_USERS.values():
        db.add(User(**u))
    db.flush()

    # Pending student ID verification for Admin demo queue
    db.add(StudentVerification(
        id="ver_demo_priya",
        user_id="usr_student_aarav",
        method="id_card",
        college_email="aarav@am.students.amrita.edu",
        id_card_filename="amrita_student_id_sample.jpg",
        status="pending",
    ))

    # 2. Kitchens (4 verified + 1 pending)
    for ks in KITCHEN_SEEDS:
        db.add(Kitchen(
            id=ks["id"],
            owner_user_id=ks["owner_user_id"],
            name=ks["name"],
            tagline=ks["tagline"],
            area=ks["area"],
            latitude=ks["latitude"],
            longitude=ks["longitude"],
            distance_km=ks["distance_km"],
            is_pure_veg=ks["is_pure_veg"],
            hygiene_rating=ks["hygiene_rating"],
            avg_rating=ks["avg_rating"],
            total_ratings=ks["total_ratings"],
            fssai_number=ks["fssai_number"],
            gstin=ks["gstin"],
            bank_account_masked=ks["bank_account_masked"],
            bank_ifsc_masked=ks["bank_ifsc_masked"],
            onboarding_status=ks["onboarding_status"],
            onboarding_note="Verified by Swiggy campus team" if ks["onboarding_status"] == "verified" else "Awaiting hygiene audit",
        ))
    db.flush()

    # 3. Seed ~140 realistic subscribers (Sample data)
    tmr = tomorrow_ist()
    tdy = today_ist()
    drop_points = ["Hostel Block A", "Hostel Block B", "Main Gate"]
    verified_kitchen_ids = ["kit_annapurna", "kit_dakshin", "kit_rasoi", "kit_millet"]
    # Weight heavily toward Annapurna so primary kitchen forecast looks crisp (~80+ lunches)
    kitchen_weights = [
        ("kit_annapurna", 62),
        ("kit_dakshin", 28),
        ("kit_rasoi", 26),
        ("kit_millet", 24),
    ]
    sample_idx = 1
    for kid, count in kitchen_weights:
        kmeta = next(x for x in KITCHEN_SEEDS if x["id"] == kid)
        day_menu = kmeta["menu"][tmr.weekday() % len(kmeta["menu"])]
        for _ in range(count):
            uid = f"usr_sample_{sample_idx:03d}"
            dp = drop_points[sample_idx % len(drop_points)]
            is_nv = False if kmeta["is_pure_veg"] else (rng.random() < 0.34)
            is_ver = rng.random() < 0.78
            dur_key = rng.choice(["7d", "15d", "30d"])
            meal_types = ["lunch"]
            if rng.random() < 0.52:
                meal_types.append("breakfast")
            if rng.random() < 0.80:
                meal_types.append("dinner")
            q = quote_plan(dur_key, meal_types, is_nv, is_ver)
            sub_id = f"sub_sample_{sample_idx:03d}"

            db.add(User(
                id=uid,
                phone=f"90000{sample_idx:05d}",
                full_name=f"Sample Student {sample_idx}",
                role="student",
                is_student_verified=is_ver,
                credit_balance_paise=0,
                drop_point=dp,
            ))
            db.add(Subscription(
                id=sub_id,
                user_id=uid,
                kitchen_id=kid,
                duration_key=dur_key,
                days_total=q.days,
                meal_types_csv=",".join(q.meal_types),
                is_nonveg=is_nv,
                is_student_verified=is_ver,
                start_date=tdy - timedelta(days=2),
                end_date=tdy + timedelta(days=q.days - 2),
                status="active",
                drop_point=dp,
                time_slot=MEAL_SLOTS_DEFAULT["lunch"],
                total_paid_paise=q.total_paid_paise,
            ))
            # Create tomorrow's meal slots (for forecast & delivery batches) + today's lunch (delivered)
            for mt in q.meal_types:
                mobj = day_menu.get(mt) or {"veg": "Homestyle meal"}
                dish = (mobj.get("nonveg") or mobj["veg"]) if is_nv else mobj["veg"]
                state = "skipped" if rng.random() < 0.08 else ("confirmed" if rng.random() < 0.45 else "scheduled")
                db.add(MealSlot(
                    id=f"ms_{sub_id}_{tmr.isoformat()}_{mt[0]}",
                    subscription_id=sub_id,
                    user_id=uid,
                    kitchen_id=kid,
                    meal_date=tmr,
                    meal_type=mt,
                    is_nonveg=is_nv,
                    dish_name=dish,
                    list_price_paise=q.per_meal_list_paise[mt],
                    paid_price_paise=q.per_meal_paid_paise[mt],
                    state=state,
                    drop_point=dp,
                    time_slot=MEAL_SLOTS_DEFAULT[mt],
                    delivery_status="preparing" if state != "skipped" else "scheduled",
                    handover_code=f"{rng.randint(1000, 9999)}",
                ))
            # Today's sample delivered meal (for ratings / on-time stats)
            if "lunch" in q.meal_types and sample_idx <= 45:
                db.add(MealSlot(
                    id=f"ms_{sub_id}_{tdy.isoformat()}_l",
                    subscription_id=sub_id,
                    user_id=uid,
                    kitchen_id=kid,
                    meal_date=tdy,
                    meal_type="lunch",
                    is_nonveg=is_nv,
                    dish_name=(day_menu["lunch"].get("nonveg") or day_menu["lunch"]["veg"]) if is_nv else day_menu["lunch"]["veg"],
                    list_price_paise=q.per_meal_list_paise["lunch"],
                    paid_price_paise=q.per_meal_paid_paise["lunch"],
                    state="delivered",
                    drop_point=dp,
                    time_slot=MEAL_SLOTS_DEFAULT["lunch"],
                    delivery_status="delivered",
                    handover_code=f"{rng.randint(1000, 9999)}",
                    rating=rng.choice([4, 4, 5, 5, 5, 3]),
                ))
            sample_idx += 1

    # 4. Sample service waste reports (past 5 days) & 2 open complaints for Admin
    for days_ago in range(1, 6):
        rdate = tdy - timedelta(days=days_ago)
        for kid, prep in [("kit_annapurna", 64), ("kit_dakshin", 28), ("kit_rasoi", 24), ("kit_millet", 22)]:
            db.add(KitchenServiceReport(
                id=f"rep_{kid}_{rdate.isoformat()}_l",
                kitchen_id=kid,
                meal_date=rdate,
                meal_type="lunch",
                prepared_count=prep,
                leftover_count=max(0, rng.randint(0, 2)),
                notes="Sample historical post-service log",
            ))

    db.add(Complaint(
        id="cmp_sample_01",
        user_id="usr_sample_001",
        kitchen_id="kit_annapurna",
        category="Delay",
        description="Lunch arrived 12 minutes past the Block A slot (sample complaint).",
        status="open",
        refund_paise=0,
    ))
    db.add(Complaint(
        id="cmp_sample_02",
        user_id="usr_sample_004",
        kitchen_id="kit_rasoi",
        category="Portion",
        description="Curd cup was missing from yesterday's dabba (sample complaint).",
        status="open",
        refund_paise=0,
    ))

    # Sample baseline MCP activity log row
    db.add(McpActivityLog(
        id=f"mcp_seed_{uuid.uuid4().hex[:6]}",
        provider="MockProvider",
        is_simulated=True,
        meal_slot_id=None,
        tool_name="get_addresses",
        request_json=json.dumps({"page": 1, "pageSize": 10}),
        response_json=json.dumps({"success": True, "note": "Seeded ready state — click 'Run MCP Flow' on any locked/tomorrow meal"}),
        status="ok",
    ))

    db.commit()

    # Hydrate Elasticsearch, Qdrant, Cassandra sample event, and Redis forecast cache
    for k in db.scalars(select(Kitchen)).all():
        index_kitchen_everywhere(db, k)
    for kid in verified_kitchen_ids:
        build_forecast_from_db(db, kid, tmr)
        cassandra_store.record_meal_event(
            kitchen_id=kid,
            meal_date=tmr.isoformat(),
            user_id="seed_system",
            meal_slot_id=f"seed_{kid}",
            meal_type="lunch",
            is_nonveg=False,
            event_type="forecast_seeded",
            details={"sample_subscribers": sample_idx - 1},
        )

    return {
        "seeded": True,
        "subscribers": sample_idx - 1,
        "kitchens_verified": len(verified_kitchen_ids),
        "kitchens_pending": 1,
    }
