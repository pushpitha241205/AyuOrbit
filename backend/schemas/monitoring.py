from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.schemas.validators import normalize_phone_country_code


class EmergencyContactCreate(BaseModel):
    elderly_id: int
    full_name: str = Field(..., min_length=2, max_length=150)
    relationship_label: str = Field(..., min_length=2, max_length=60)
    phone_country_code: str = Field(default="+91")
    phone_number: str = Field(..., min_length=6, max_length=30)
    email: Optional[EmailStr] = None
    priority_order: int = Field(default=1, ge=1, le=20)
    notify_sms: bool = True
    notify_call: bool = False

    @field_validator("phone_country_code", mode="before")
    @classmethod
    def _validate_phone_country_code(cls, v: str) -> str:
        return normalize_phone_country_code(v)


class EmergencyContactOut(BaseModel):
    id: int
    elderly_id: int
    full_name: str
    relationship_label: str
    phone_country_code: str
    phone_number: str
    email: Optional[str] = None
    priority_order: int
    notify_sms: bool
    notify_call: bool

    model_config = {"from_attributes": True}


class SOSCreate(BaseModel):
    elderly_id: int
    alert_type: str = Field(default="manual_sos", max_length=50)
    trigger_source: Literal["in_app_sos", "voice_assistant", "esp32_button", "mpu6050_experimental", "offline_fallback"] = "in_app_sos"
    severity: Literal["warning", "high", "critical"] = "critical"
    message: Optional[str] = Field(default="Immediate assistance requested.", max_length=1000)


class AlertResolveRequest(BaseModel):
    resolution_notes: str = Field(..., min_length=2, max_length=1000)


class EmergencyAlertOut(BaseModel):
    id: int
    elderly_id: int
    elderly_name: Optional[str] = None
    device_id: Optional[int] = None
    alert_type: str
    trigger_source: str
    severity: str
    status: str
    message: Optional[str] = None
    triggered_at_utc: datetime
    elderly_local_time: Optional[dict] = None
    viewer_local_time: Optional[dict] = None
    acknowledged_at_utc: Optional[datetime] = None
    resolved_at_utc: Optional[datetime] = None
    resolution_notes: Optional[str] = None


class CaregiverTaskCreate(BaseModel):
    elderly_id: int
    caregiver_user_id: int
    task_type: str = Field(default="daily_care", max_length=50)
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    due_at_utc: Optional[datetime] = None


class CaregiverTaskUpdate(BaseModel):
    status: Literal["pending", "in_progress", "completed", "cancelled"]
    notes: Optional[str] = None


class CaregiverTaskOut(BaseModel):
    id: int
    elderly_id: int
    elderly_name: Optional[str] = None
    caregiver_user_id: int
    medication_log_id: Optional[int] = None
    appointment_id: Optional[int] = None
    emergency_alert_id: Optional[int] = None
    task_type: str
    title: str
    description: Optional[str] = None
    status: str
    due_at_utc: Optional[datetime] = None
    completed_at_utc: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime


class HealthReadingCreate(BaseModel):
    elderly_id: int
    device_id: Optional[int] = None
    heart_rate_bpm: Optional[Decimal] = Field(default=None, ge=25, le=240)
    estimated_spo2_pct: Optional[Decimal] = Field(default=None, ge=50, le=100)
    temperature_c: Optional[Decimal] = Field(default=None, ge=30, le=45)
    activity_level: Optional[Literal["resting", "low", "moderate", "active"]] = "resting"
    step_count: Optional[int] = Field(default=None, ge=0)
    is_estimated: bool = True
    source: str = Field(default="manual", max_length=40)


class HealthReadingOut(BaseModel):
    id: int
    elderly_id: int
    device_id: Optional[int] = None
    heart_rate_bpm: Optional[Decimal] = None
    estimated_spo2_pct: Optional[Decimal] = None
    temperature_c: Optional[Decimal] = None
    activity_level: Optional[str] = None
    step_count: Optional[int] = None
    is_estimated: bool
    is_anomalous: bool
    source: str
    recorded_at_utc: datetime
    disclaimer: str = "Readings marked estimated are wellness indicators, not clinical diagnoses."


class SensorDeviceCreate(BaseModel):
    device_uid: str = Field(..., min_length=3, max_length=100)
    elderly_id: Optional[int] = None
    facility_id: Optional[int] = None
    room_id: Optional[int] = None
    device_name: str = Field(..., min_length=2, max_length=150)
    device_type: Literal["esp32_wearable", "esp32_smart_home", "esp32_sos_button", "medicine_box_sensor"] = "esp32_smart_home"
    mqtt_topic: Optional[str] = None
    firmware_version: Optional[str] = "1.0.0"


class SensorDeviceOut(BaseModel):
    id: int
    device_uid: str
    elderly_id: Optional[int] = None
    facility_id: Optional[int] = None
    room_id: Optional[int] = None
    device_name: str
    device_type: str
    mqtt_topic: Optional[str] = None
    firmware_version: Optional[str] = None
    status: str
    last_seen_at_utc: Optional[datetime] = None

    model_config = {"from_attributes": True}


class IoTTelemetryIngest(BaseModel):
    device_uid: str
    event_type: Literal[
        "vitals",
        "physical_sos_button",
        "experimental_fall_alert",
        "motion_detected",
        "night_light_auto",
        "door_opened",
        "medicine_box_opened",
        "heartbeat",
    ] = "vitals"
    heart_rate_bpm: Optional[float] = None
    estimated_spo2_pct: Optional[float] = None
    temperature_c: Optional[float] = None
    activity_level: Optional[str] = None
    step_count: Optional[int] = None
    night_light_on: Optional[bool] = None
    door_state: Optional[str] = None
    payload_extra: Optional[dict[str, Any]] = None


class VoiceQueryRequest(BaseModel):
    elderly_id: int
    query_text: str = Field(..., min_length=1, max_length=500)
    language: Literal["en", "te", "hi"] = "en"


class VoiceQueryResponse(BaseModel):
    intent: str
    language: str
    reply_text: str
    action_hint: Optional[str] = None
    data: Optional[dict[str, Any]] = None
