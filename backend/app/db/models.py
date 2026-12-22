from __future__ import annotations

from datetime import date, datetime, timezone
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.postgres import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    phone: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_student_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    credit_balance_paise: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    drop_point: Mapped[str] = mapped_column(String(80), default="Hostel Block A", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StudentVerification(Base):
    __tablename__ = "student_verifications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(24), nullable=False)  # college_email | id_card
    college_email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    id_card_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending | verified | rejected
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Kitchen(Base):
    __tablename__ = "kitchens"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_user_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    tagline: Mapped[str] = mapped_column(String(220), nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_pure_veg: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hygiene_rating: Mapped[str] = mapped_column(String(32), default="A+ Verified", nullable=False)
    avg_rating: Mapped[float] = mapped_column(Float, default=4.5, nullable=False)
    total_ratings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fssai_number: Mapped[str] = mapped_column(String(32), nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(24), nullable=True)
    bank_account_masked: Mapped[str] = mapped_column(String(32), default="XXXX-XXXX-4321", nullable=False)
    bank_ifsc_masked: Mapped[str] = mapped_column(String(24), default="SBIN000XXXX", nullable=False)
    onboarding_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    onboarding_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kitchen_id: Mapped[str] = mapped_column(String(64), ForeignKey("kitchens.id", ondelete="CASCADE"), nullable=False, index=True)
    duration_key: Mapped[str] = mapped_column(String(16), nullable=False)  # 7d | 15d | 30d | 365d
    days_total: Mapped[int] = mapped_column(Integer, nullable=False)
    meal_types_csv: Mapped[str] = mapped_column(String(64), nullable=False)  # "breakfast,lunch,dinner"
    is_nonveg: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_student_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    paused_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    drop_point: Mapped[str] = mapped_column(String(120), nullable=False)
    time_slot: Mapped[str] = mapped_column(String(40), nullable=False)
    total_paid_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class MealSlot(Base):
    __tablename__ = "meal_slots"
    __table_args__ = (
        UniqueConstraint("subscription_id", "meal_date", "meal_type", name="uq_meal_slot_sub_date_type"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subscription_id: Mapped[str] = mapped_column(String(64), ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kitchen_id: Mapped[str] = mapped_column(String(64), ForeignKey("kitchens.id", ondelete="CASCADE"), nullable=False, index=True)
    meal_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    meal_type: Mapped[str] = mapped_column(String(16), nullable=False)  # breakfast | lunch | dinner
    is_nonveg: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dish_name: Mapped[str] = mapped_column(String(180), nullable=False)
    list_price_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    paid_price_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    state: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False, index=True)
    drop_point: Mapped[str] = mapped_column(String(120), nullable=False)
    time_slot: Mapped[str] = mapped_column(String(40), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False)
    handover_code: Mapped[str] = mapped_column(String(4), nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rating_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    mcp_order_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)  # simulated_paid | pending | refunded
    reference_id: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CreditLedger(Base):
    """Append-only credit ledger."""
    __tablename__ = "credit_ledger"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meal_slot_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("meal_slots.id", ondelete="SET NULL"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)  # skip_credit | skip_reversal | admin_refund | plan_credit_used
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kitchen_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("kitchens.id", ondelete="SET NULL"), nullable=True)
    meal_slot_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("meal_slots.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    refund_paise: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KitchenServiceReport(Base):
    __tablename__ = "kitchen_service_reports"
    __table_args__ = (
        UniqueConstraint("kitchen_id", "meal_date", "meal_type", name="uq_service_report_kitchen_date_type"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kitchen_id: Mapped[str] = mapped_column(String(64), ForeignKey("kitchens.id", ondelete="CASCADE"), nullable=False, index=True)
    meal_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal_type: Mapped[str] = mapped_column(String(16), nullable=False)
    prepared_count: Mapped[int] = mapped_column(Integer, nullable=False)
    leftover_count: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OutboxEvent(Base):
    __tablename__ = "outbox"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class McpActivityLog(Base):
    __tablename__ = "mcp_activity_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    meal_slot_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    request_json: Mapped[str] = mapped_column(Text, nullable=False)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
