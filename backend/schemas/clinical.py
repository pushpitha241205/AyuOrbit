from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class HospitalVisitCreate(BaseModel):
    elderly_id: int
    doctor_id: Optional[int] = None
    hospital_name: str = Field(..., min_length=2, max_length=200)
    doctor_name: Optional[str] = None
    visit_date: date
    visit_type: Literal["outpatient", "inpatient", "emergency", "telehealth"] = "outpatient"
    diagnosis_summary: Optional[str] = None
    discharge_notes: Optional[str] = None
    follow_up_date: Optional[date] = None


class HospitalVisitOut(BaseModel):
    id: int
    elderly_id: int
    doctor_id: Optional[int] = None
    hospital_name: str
    doctor_name: Optional[str] = None
    visit_date: date
    visit_type: str
    diagnosis_summary: Optional[str] = None
    discharge_notes: Optional[str] = None
    follow_up_date: Optional[date] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class MedicalRecordOut(BaseModel):
    id: int
    elderly_id: int
    hospital_visit_id: Optional[int] = None
    doctor_id: Optional[int] = None
    report_type: str
    title: str
    hospital_name: Optional[str] = None
    doctor_name: Optional[str] = None
    visit_date: Optional[date] = None
    follow_up_date: Optional[date] = None
    file_mime_type: Optional[str] = None
    file_size_bytes: Optional[int] = None
    notes: Optional[str] = None
    download_url: str
    created_at: datetime


class AppointmentCreate(BaseModel):
    elderly_id: int
    doctor_id: Optional[int] = None
    doctor_name: str = Field(..., min_length=2, max_length=150)
    hospital_name: str = Field(..., min_length=2, max_length=200)
    appointment_datetime_local: datetime
    timezone: Optional[str] = None
    reason: str = Field(..., min_length=2)
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None


class AppointmentUpdate(BaseModel):
    status: Optional[Literal["scheduled", "completed", "cancelled", "rescheduled"]] = None
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None


class AppointmentOut(BaseModel):
    id: int
    elderly_id: int
    doctor_id: Optional[int] = None
    doctor_name: str
    hospital_name: str
    appointment_at_utc: datetime
    elderly_local_time: dict
    viewer_local_time: dict
    reason: str
    status: str
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None
    reminder_sent: bool
    created_at: datetime
