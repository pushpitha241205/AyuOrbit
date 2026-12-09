from datetime import date, datetime, time
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base, utcnow

BigIntPK = BigInteger().with_variant(Integer, "sqlite")


class Medicine(Base):
    __tablename__ = "medicines"
    __table_args__ = (Index("idx_med_elderly", "elderly_id", "is_active"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    doctor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    dosage: Mapped[str] = mapped_column(String(100), nullable=False)
    form_type: Mapped[str] = mapped_column(String(50), default="tablet", nullable=False)
    quantity_per_strip: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    daily_frequency: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    food_instruction: Mapped[str] = mapped_column(String(30), default="after_food", nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    medicine_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    prescription_attachment_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class MedicineSchedule(Base):
    __tablename__ = "medicine_schedules"
    __table_args__ = (Index("idx_ms_elderly", "elderly_id", "is_active"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    scheduled_time_local: Mapped[time] = mapped_column(Time, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    dosage_units: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("1.00"), nullable=False)
    first_reminder_offset_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    second_reminder_offset_min: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    caregiver_escalate_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    family_escalate_min: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    voice_call_escalate_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MedicationLog(Base):
    """Tracks exact confirmation, dismissal (never counted as taken), and escalation."""

    __tablename__ = "medication_logs"
    __table_args__ = (
        Index("idx_ml_elderly_date", "elderly_id", "scheduled_for_utc"),
        Index("idx_ml_status", "status"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("medicine_schedules.id", ondelete="CASCADE"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    scheduled_for_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # scheduled | self_confirmed | missed | unconfirmed | sensor_detected_access
    status: Mapped[str] = mapped_column(String(40), default="scheduled", nullable=False)
    confirmed_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    confirmation_method: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    alarm_dismissed_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    caregiver_acknowledged_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    caregiver_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class MedicineInventory(Base):
    __tablename__ = "medicine_inventory"
    __table_args__ = (
        Index("idx_mi_elderly", "elderly_id"),
        Index("idx_mi_expiry", "expiry_date"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), unique=True, nullable=False)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    total_purchased: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0.00"), nullable=False)
    refill_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    latest_purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    estimated_finish_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    low_stock_alert_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expiry_alert_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class MedicinePurchase(Base):
    __tablename__ = "medicine_purchases"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("medicine_inventory.id", ondelete="CASCADE"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    quantity_added: Mapped[int] = mapped_column(Integer, nullable=False)
    strips_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    cost_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    currency_code: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    pharmacy_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
