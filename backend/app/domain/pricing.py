"""Integer-paise pricing engine for Campus Meal Pass.
Formula:
  price_per_meal_paid = (list_price + nonveg_surcharge) * (1 - duration_discount) * (0.9 if verified_student else 1.0)
All values are exact integer paise (INR 1 = 100 paise) using Decimal ROUND_HALF_UP.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from app.config import get_settings

LIST_PRICE_PAISE: dict[str, int] = {
    "breakfast": 5000,  # Rs 50
    "lunch": 8000,      # Rs 80
    "dinner": 8000,     # Rs 80
}

NONVEG_SURCHARGE_PAISE = 2000  # Rs 20 per meal

DURATIONS: dict[str, dict] = {
    "7d": {"label": "1 week", "days": 7, "discount_pct": 0, "feature_flagged": False},
    "15d": {"label": "15 days", "days": 15, "discount_pct": 5, "feature_flagged": False},
    "30d": {"label": "1 month", "days": 30, "discount_pct": 10, "feature_flagged": False},
    "365d": {"label": "1 year", "days": 365, "discount_pct": 20, "feature_flagged": True},
}

MEAL_SLOTS_DEFAULT = {
    "breakfast": "07:30 - 09:00 AM",
    "lunch": "12:30 - 01:30 PM",
    "dinner": "07:30 - 09:00 PM",
}


def _round_paise(val: Decimal) -> int:
    return int(val.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def meal_paid_price_paise(
    meal_type: str,
    duration_key: str,
    is_nonveg: bool,
    is_student_verified: bool,
    allow_annual_override: bool | None = None,
) -> tuple[int, int]:
    """Return (list_plus_surcharge_paise, paid_price_paise) for a single meal."""
    if meal_type not in LIST_PRICE_PAISE:
        raise ValueError(f"Unsupported meal type: {meal_type}")
    if duration_key not in DURATIONS:
        raise ValueError(f"Unsupported duration: {duration_key}")

    settings = get_settings()
    annual_enabled = settings.enable_annual_plan if allow_annual_override is None else allow_annual_override
    if DURATIONS[duration_key]["feature_flagged"] and not annual_enabled:
        raise ValueError("Annual (1 year) plan is disabled by feature flag ENABLE_ANNUAL_PLAN=false")

    base_paise = LIST_PRICE_PAISE[meal_type] + (NONVEG_SURCHARGE_PAISE if is_nonveg else 0)
    dur_mult = Decimal(100 - DURATIONS[duration_key]["discount_pct"]) / Decimal(100)
    student_mult = Decimal("0.9") if is_student_verified else Decimal("1")
    paid_paise = _round_paise(Decimal(base_paise) * dur_mult * student_mult)
    return base_paise, paid_paise


@dataclass(frozen=True)
class PlanQuote:
    duration_key: str
    duration_label: str
    days: int
    discount_pct: int
    meal_types: list[str]
    is_nonveg: bool
    is_student_verified: bool
    per_meal_list_paise: dict[str, int]
    per_meal_paid_paise: dict[str, int]
    gross_total_paise: int
    duration_discount_paise: int
    student_discount_paise: int
    total_paid_paise: int
    per_day_paid_paise: int
    pricing_label: str = "Sample pricing"


def quote_plan(
    duration_key: str,
    meal_types: list[str],
    is_nonveg: bool,
    is_student_verified: bool,
    allow_annual_override: bool | None = None,
) -> PlanQuote:
    unique_meals = [m for m in ["breakfast", "lunch", "dinner"] if m in set(meal_types)]
    if not unique_meals:
        raise ValueError("Select at least one meal type")
    if duration_key not in DURATIONS:
        raise ValueError(f"Unsupported duration: {duration_key}")

    settings = get_settings()
    annual_enabled = settings.enable_annual_plan if allow_annual_override is None else allow_annual_override
    dur = DURATIONS[duration_key]
    if dur["feature_flagged"] and not annual_enabled:
        raise ValueError("Annual (1 year) plan is disabled by feature flag ENABLE_ANNUAL_PLAN=false")

    days = dur["days"]
    per_meal_list: dict[str, int] = {}
    per_meal_paid: dict[str, int] = {}

    gross_per_day = 0
    after_dur_per_day = 0
    paid_per_day = 0
    dur_mult = Decimal(100 - dur["discount_pct"]) / Decimal(100)

    for mt in unique_meals:
        base_p, paid_p = meal_paid_price_paise(
            mt, duration_key, is_nonveg, is_student_verified, allow_annual_override=annual_enabled
        )
        per_meal_list[mt] = base_p
        per_meal_paid[mt] = paid_p
        gross_per_day += base_p
        after_dur_per_day += _round_paise(Decimal(base_p) * dur_mult)
        paid_per_day += paid_p

    gross_total = gross_per_day * days
    after_dur_total = after_dur_per_day * days
    total_paid = paid_per_day * days
    duration_discount = gross_total - after_dur_total
    student_discount = after_dur_total - total_paid

    return PlanQuote(
        duration_key=duration_key,
        duration_label=dur["label"],
        days=days,
        discount_pct=dur["discount_pct"],
        meal_types=unique_meals,
        is_nonveg=is_nonveg,
        is_student_verified=is_student_verified,
        per_meal_list_paise=per_meal_list,
        per_meal_paid_paise=per_meal_paid,
        gross_total_paise=gross_total,
        duration_discount_paise=duration_discount,
        student_discount_paise=student_discount,
        total_paid_paise=total_paid,
        per_day_paid_paise=paid_per_day,
    )
