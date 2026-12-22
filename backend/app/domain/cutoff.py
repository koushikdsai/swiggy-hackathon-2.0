"""Cut-off rules (9:00 PM IST the previous day) and pause date-extension logic."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.config import get_settings

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> date:
    return now_ist().date()


def tomorrow_ist() -> date:
    return today_ist() + timedelta(days=1)


def next_modifiable_date(at: datetime | None = None) -> date:
    """Tomorrow if before 9:00 PM IST cut-off; day after tomorrow once cut-off passes."""
    tmr = tomorrow_ist()
    return (tmr + timedelta(days=1)) if is_meal_locked(tmr, at=at) else tmr


def cutoff_for_meal(meal_date: date, cutoff_hour: int | None = None) -> datetime:
    """Return 21:00 IST on (meal_date - 1 day)."""
    hour = get_settings().cutoff_hour_ist if cutoff_hour is None else cutoff_hour
    prev_day = meal_date - timedelta(days=1)
    return datetime.combine(prev_day, time(hour=hour, minute=0, second=0), tzinfo=IST)


def is_meal_locked(meal_date: date, at: datetime | None = None, cutoff_hour: int | None = None) -> bool:
    """True strictly when `at` >= 21:00 IST on the previous day."""
    ref = now_ist() if at is None else (at.astimezone(IST) if at.tzinfo else at.replace(tzinfo=IST))
    return ref >= cutoff_for_meal(meal_date, cutoff_hour=cutoff_hour)


def can_modify_meal(meal_date: date, current_state: str, at: datetime | None = None) -> bool:
    if current_state in {"locked", "delivered"}:
        return False
    return not is_meal_locked(meal_date, at=at)


def compute_pause_extension(
    current_end_date: date,
    slot_dates: list[date],
    at: datetime | None = None,
) -> tuple[list[date], date]:
    """Identify unlocked future meal dates and extend plan end_date by paused day count."""
    unlocked_dates = sorted({d for d in slot_dates if not is_meal_locked(d, at=at)})
    new_end = current_end_date + timedelta(days=len(unlocked_dates))
    return unlocked_dates, new_end
