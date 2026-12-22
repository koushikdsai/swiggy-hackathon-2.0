import pytest
from app.domain.pricing import meal_paid_price_paise, quote_plan


def test_integer_paise_verified_student_15d():
    q = quote_plan("15d", ["lunch", "dinner"], is_nonveg=False, is_student_verified=True, allow_annual_override=False)
    assert q.per_meal_list_paise == {"lunch": 8000, "dinner": 8000}
    assert q.per_meal_paid_paise == {"lunch": 6840, "dinner": 6840}
    assert q.gross_total_paise == 240000
    assert q.duration_discount_paise == 12000
    assert q.student_discount_paise == 22800
    assert q.total_paid_paise == 205200  # Rs 2,052 exact


def test_unverified_student_pays_no_student_discount():
    q = quote_plan("15d", ["lunch", "dinner"], is_nonveg=False, is_student_verified=False, allow_annual_override=False)
    assert q.student_discount_paise == 0
    assert q.total_paid_paise == 228000  # Rs 2,280 exact


def test_nonveg_surcharge_and_30d_all_meals():
    q = quote_plan("30d", ["breakfast", "lunch", "dinner"], is_nonveg=True, is_student_verified=True, allow_annual_override=False)
    assert q.per_meal_list_paise == {"breakfast": 7000, "lunch": 10000, "dinner": 10000}
    assert q.per_meal_paid_paise == {"breakfast": 5670, "lunch": 8100, "dinner": 8100}
    assert q.total_paid_paise == 656100  # Rs 6,561 exact


def test_1_week_no_duration_discount():
    q = quote_plan("7d", ["lunch", "dinner"], is_nonveg=False, is_student_verified=True, allow_annual_override=False)
    assert q.duration_discount_paise == 0
    assert q.total_paid_paise == 100800  # Rs 1,008 exact


def test_annual_plan_blocked_when_flag_off_and_works_when_on():
    with pytest.raises(ValueError, match="feature flag"):
        quote_plan("365d", ["lunch"], is_nonveg=False, is_student_verified=True, allow_annual_override=False)
    q = quote_plan("365d", ["lunch"], is_nonveg=False, is_student_verified=True, allow_annual_override=True)
    # 8000 * 0.80 * 0.90 = 5760 paise/meal
    assert q.per_meal_paid_paise["lunch"] == 5760
    assert q.total_paid_paise == 5760 * 365


def test_skip_credit_always_equals_paid_price_never_list_price():
    list_p, paid_p = meal_paid_price_paise("lunch", "30d", is_nonveg=False, is_student_verified=True, allow_annual_override=False)
    assert list_p == 8000
    assert paid_p == 6480
    assert paid_p < list_p
