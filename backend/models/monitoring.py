from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base, utcnow

BigIntPK = BigInteger().with_variant(Integer, "sqlite")


class SensorDevice(Base):
    __tablename__ = "sensor_devices"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    device_uid: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    elderly_id: Mapped[Optional[int]] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="SET NULL"), nullable=True)
    facility_id: Mapped[Optional[int]] = mapped_column(ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True)
    room_id: Mapped[Optional[int]] = mapped_column(ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True)
    device_name: Mapped[str] = mapped_column(String(150), nullable=False)
    device_type: Mapped[str] = mapped_column(String(60), nullable=False)
    mqtt_topic: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    firmware_version: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="offline", nullable=False)
    last_seen_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class HealthReading(Base):
    __tablename__ = "health_readings"
    __table_args__ = (Index("idx_hr_elderly_time", "elderly_id", "recorded_at_utc"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sensor_devices.id", ondelete="SET NULL"), nullable=True)
    heart_rate_bpm: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    estimated_spo2_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    temperature_c: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    activity_level: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    step_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_anomalous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)
    recorded_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DeviceEvent(Base):
    __tablename__ = "device_events"
    __table_args__ = (Index("idx_de_device_time", "device_id", "occurred_at_utc"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("sensor_devices.id", ondelete="CASCADE"), nullable=False)
    elderly_id: Mapped[Optional[int]] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="SET NULL"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    payload_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)
    occurred_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"
    __table_args__ = (Index("idx_ec_elderly", "elderly_id", "priority_order"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    relationship_label: Mapped[str] = mapped_column(String(60), nullable=False)
    phone_country_code: Mapped[str] = mapped_column(String(10), default="+91", nullable=False)
    phone_number: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    priority_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notify_sms: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_call: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EmergencyAlert(Base):
    __tablename__ = "emergency_alerts"
    __table_args__ = (Index("idx_ea_elderly_status", "elderly_id", "status", "triggered_at_utc"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sensor_devices.id", ondelete="SET NULL"), nullable=True)
    triggered_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    trigger_source: Mapped[str] = mapped_column(String(40), default="in_app_sos", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="critical", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    triggered_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    acknowledged_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CaregiverTask(Base):
    __tablename__ = "caregiver_tasks"
    __table_args__ = (Index("idx_ct_caregiver_status", "caregiver_user_id", "status"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    elderly_id: Mapped[int] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="CASCADE"), nullable=False)
    caregiver_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    medication_log_id: Mapped[Optional[int]] = mapped_column(ForeignKey("medication_logs.id", ondelete="SET NULL"), nullable=True)
    appointment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    emergency_alert_id: Mapped[Optional[int]] = mapped_column(ForeignKey("emergency_alerts.id", ondelete="SET NULL"), nullable=True)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    due_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("idx_notif_user_read", "user_id", "is_read", "sent_at_utc"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    elderly_id: Mapped[Optional[int]] = mapped_column(ForeignKey("elderly_profiles.id", ondelete="SET NULL"), nullable=True)
    channel: Mapped[str] = mapped_column(String(30), default="in_app", nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sent_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    read_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
