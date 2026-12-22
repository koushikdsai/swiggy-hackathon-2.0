from datetime import date, datetime
from app.domain.cutoff import IST, compute_pause_extension, cutoff_for_meal, is_meal_locked
from app.domain.forecasting import suggested_prep_count


def test_cutoff_boundary_9pm_ist():
    meal_day = date(2026, 12, 23)
    assert cutoff_for_meal(meal_day, cutoff_hour=21) == datetime(2026, 12, 22, 21, 0, 0, tzinfo=IST)

    before = datetime(2026, 12, 22, 20, 59, 59, tzinfo=IST)
    exact = datetime(2026, 12, 22, 21, 0, 0, tzinfo=IST)
    after = datetime(2026, 12, 22, 21, 5, 0, tzinfo=IST)

    assert is_meal_locked(meal_day, at=before, cutoff_hour=21) is False
    assert is_meal_locked(meal_day, at=exact, cutoff_hour=21) is True
    assert is_meal_locked(meal_day, at=after, cutoff_hour=21) is True


def test_pause_extends_end_date_only_for_unlocked_dates():
    at = datetime(2026, 12, 22, 21, 30, 0, tzinfo=IST)
    # Dec 23 is locked (cut-off 9 PM Dec 22 passed); Dec 24 & Dec 25 are unlocked
    slot_dates = [date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 24), date(2026, 12, 25)]
    unlocked, new_end = compute_pause_extension(date(2026, 12, 25), slot_dates, at=at)
    assert unlocked == [date(2026, 12, 24), date(2026, 12, 25)]
    assert new_end == date(2026, 12, 27)


def test_suggested_prep_ceil_integer_accuracy():
    assert suggested_prep_count(0) == 0
    assert suggested_prep_count(140) == 147  # No float overshoot to 148
    assert suggested_prep_count(141) == 149  # ceil(148.05)
    assert suggested_prep_count(142) == 150  # ceil(149.10)
    assert suggested_prep_count(200) == 210
