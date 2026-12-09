from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ScheduleInput(BaseModel):
    scheduled_time_local: time
    dosage_units: Decimal = Field(default=Decimal("1.00"), gt=0)
    first_reminder_offset_min: int = Field(default=0, ge=0, le=120)
    second_reminder_offset_min: int = Field(default=15, ge=1, le=180)
    caregiver_escalate_min: int = Field(default=30, ge=5, le=240)
    family_escalate_min: int = Field(default=45, ge=10, le=360)
    voice_call_escalate_min: Optional[int] = Field(default=None, ge=15, le=480)


class MedicineCreate(BaseModel):
    elderly_id: int
    doctor_id: Optional[int] = None
    name: str = Field(..., min_length=2, max_length=200)
    dosage: str = Field(..., min_length=1, max_length=100)
    form_type: str = Field(default="tablet", max_length=50)
    quantity_per_strip: int = Field(default=10, ge=1, le=500)
    daily_frequency: int = Field(default=1, ge=1, le=12)
    food_instruction: Literal["before_food", "after_food", "with_food", "anytime"] = "after_food"
    start_date: date
    end_date: Optional[date] = None
    medicine_image_url: Optional[str] = None
    prescription_attachment_url: Optional[str] = None
    notes: Optional[str] = None
    schedules: list[ScheduleInput] = Field(..., min_length=1)
    initial_quantity: int = Field(default=0, ge=0)
    purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    refill_threshold: int = Field(default=5, ge=0, le=500)


class ScheduleOut(BaseModel):
    id: int
    medicine_id: int
    elderly_id: int
    scheduled_time_local: time
    timezone: str
    dosage_units: Decimal
    first_reminder_offset_min: int
    second_reminder_offset_min: int
    caregiver_escalate_min: int
    family_escalate_min: int
    voice_call_escalate_min: Optional[int] = None
    is_active: bool

    model_config = {"from_attributes": True}


class InventoryOut(BaseModel):
    id: int
    medicine_id: int
    medicine_name: Optional[str] = None
    elderly_id: int
    total_purchased: int
    remaining_quantity: Decimal
    refill_threshold: int
    latest_purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    estimated_finish_date: Optional[date] = None
    is_low_stock: bool = False
    is_expiring_soon: bool = False
    is_expired: bool = False


class MedicineOut(BaseModel):
    id: int
    elderly_id: int
    doctor_id: Optional[int] = None
    name: str
    dosage: str
    form_type: str
    quantity_per_strip: int
    daily_frequency: int
    food_instruction: str
    start_date: date
    end_date: Optional[date] = None
    medicine_image_url: Optional[str] = None
    prescription_attachment_url: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool
    schedules: list[ScheduleOut] = []
    inventory: Optional[InventoryOut] = None


class MedicationLogOut(BaseModel):
    id: int
    schedule_id: int
    medicine_id: int
    medicine_name: str
    dosage: str
    food_instruction: str
    medicine_image_url: Optional[str] = None
    elderly_id: int
    scheduled_for_utc: datetime
    elderly_local_time: dict
    viewer_local_time: dict
    status: str
    confirmed_at_utc: Optional[datetime] = None
    confirmation_method: Optional[str] = None
    alarm_dismissed_at_utc: Optional[datetime] = None
    escalation_level: int
    caregiver_acknowledged_at_utc: Optional[datetime] = None
    resolution_notes: Optional[str] = None


class ConfirmDoseRequest(BaseModel):
    confirmation_method: Literal["in_app_button", "voice_assistant", "caregiver_assisted", "sensor_access"] = "in_app_button"


class CaregiverResolveRequest(BaseModel):
    resolution_notes: str = Field(..., min_length=3, max_length=1000)
    mark_as_taken: bool = False


class PurchaseCreate(BaseModel):
    quantity_added: int = Field(..., ge=1, le=10000)
    strips_count: Optional[int] = Field(default=None, ge=1)
    purchase_date: date
    expiry_date: Optional[date] = None
    cost_amount: Optional[Decimal] = Field(default=None, ge=0)
    currency_code: str = Field(default="INR", max_length=10)
    pharmacy_name: Optional[str] = None


class InventoryAdjustRequest(BaseModel):
    remaining_quantity: Decimal = Field(..., ge=0)
    refill_threshold: Optional[int] = Field(default=None, ge=0)
    expiry_date: Optional[date] = None
