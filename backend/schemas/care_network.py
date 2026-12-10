from datetime import date, datetime, time
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class FacilityCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    registration_number: Optional[str] = None
    address: str = Field(..., min_length=4)
    city: str = Field(..., min_length=2, max_length=100)
    state: Optional[str] = None
    country_code: str = Field(default="IN", max_length=5)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    phone: str = Field(..., min_length=6, max_length=40)
    email: Optional[EmailStr] = None
    admin_user_id: Optional[int] = None


class FacilityOut(BaseModel):
    id: int
    name: str
    registration_number: Optional[str] = None
    address: str
    city: str
    state: Optional[str] = None
    country_code: str
    timezone: str
    phone: str
    email: Optional[str] = None
    admin_user_id: Optional[int] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RoomCreate(BaseModel):
    facility_id: int
    room_number: str = Field(..., min_length=1, max_length=50)
    floor: Optional[str] = None
    wing: Optional[str] = None
    capacity: int = Field(default=1, ge=1, le=20)


class RoomOut(BaseModel):
    id: int
    facility_id: int
    room_number: str
    floor: Optional[str] = None
    wing: Optional[str] = None
    capacity: int
    is_occupied: bool

    model_config = {"from_attributes": True}


class DoctorCreate(BaseModel):
    user_id: Optional[int] = None
    full_name: str = Field(..., min_length=2, max_length=150)
    specialization: Optional[str] = None
    hospital_name: Optional[str] = None
    license_number: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    country_code: str = "IN"
    timezone: str = "Asia/Kolkata"


class DoctorOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    full_name: str
    specialization: Optional[str] = None
    hospital_name: Optional[str] = None
    license_number: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    country_code: str
    timezone: str

    model_config = {"from_attributes": True}


class ElderlyProfileCreate(BaseModel):
    user_id: Optional[int] = None
    elderly_user_email: Optional[EmailStr] = None
    facility_id: Optional[int] = None
    room_id: Optional[int] = None
    primary_doctor_id: Optional[int] = None
    full_name: str = Field(..., min_length=2, max_length=150)
    date_of_birth: Optional[date] = None
    age: Optional[int] = Field(default=None, ge=40, le=120)
    gender: Optional[str] = None
    profile_photo_url: Optional[str] = None
    blood_group: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country_code: str = "IN"
    timezone: str = "Asia/Kolkata"
    preferred_language: Literal["en", "te", "hi"] = "en"
    contact_phone: Optional[str] = None
    allergies: Optional[str] = None
    medical_conditions: Optional[str] = None
    medical_history: Optional[str] = None
    living_situation: Literal["alone", "with_family", "old_age_home"] = "alone"
    relationship_to_creator: Optional[str] = Field(default="parent", max_length=50)


class ElderlyProfileUpdate(BaseModel):
    facility_id: Optional[int] = None
    room_id: Optional[int] = None
    primary_doctor_id: Optional[int] = None
    full_name: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=40, le=120)
    blood_group: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    timezone: Optional[str] = None
    preferred_language: Optional[Literal["en", "te", "hi"]] = None
    contact_phone: Optional[str] = None
    allergies: Optional[str] = None
    medical_conditions: Optional[str] = None
    medical_history: Optional[str] = None
    living_situation: Optional[Literal["alone", "with_family", "old_age_home"]] = None


class ElderlyProfileOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    facility_id: Optional[int] = None
    room_id: Optional[int] = None
    primary_doctor_id: Optional[int] = None
    full_name: str
    date_of_birth: Optional[date] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    profile_photo_url: Optional[str] = None
    blood_group: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country_code: str
    timezone: str
    preferred_language: str
    contact_phone: Optional[str] = None
    allergies: Optional[str] = None
    medical_conditions: Optional[str] = None
    medical_history: Optional[str] = None
    living_situation: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class FamilyLinkRequest(BaseModel):
    user_email: Optional[EmailStr] = None
    user_id: Optional[int] = None
    relationship_type: str = Field(default="daughter", max_length=50)
    is_primary_contact: bool = False
    is_guardian: bool = False
    can_view_medications: bool = True
    can_manage_medications: bool = True
    can_view_medical_records: bool = True
    can_upload_medical_records: bool = True
    can_view_vitals: bool = True
    can_receive_sos: bool = True
    can_manage_appointments: bool = True


class FamilyPermissionOut(BaseModel):
    family_member_id: int
    user_id: int
    user_full_name: str
    user_email: str
    user_timezone: str
    elderly_id: int
    relationship_type: str
    is_primary_contact: bool
    is_guardian: bool
    can_view_medications: bool
    can_manage_medications: bool
    can_view_medical_records: bool
    can_upload_medical_records: bool
    can_view_vitals: bool
    can_receive_sos: bool
    can_manage_appointments: bool
    revoked_at: Optional[datetime] = None


class CaregiverAssignRequest(BaseModel):
    caregiver_user_id: int
    elderly_id: int
    facility_id: Optional[int] = None
    shift_name: Optional[str] = Field(default="Morning Shift", max_length=50)
    shift_start_time: Optional[time] = None
    shift_end_time: Optional[time] = None
    is_primary: bool = True


class CaregiverAssignOut(BaseModel):
    id: int
    caregiver_user_id: int
    caregiver_name: Optional[str] = None
    elderly_id: int
    elderly_name: Optional[str] = None
    facility_id: Optional[int] = None
    shift_name: Optional[str] = None
    shift_start_time: Optional[time] = None
    shift_end_time: Optional[time] = None
    is_primary: bool
    is_active: bool
    assigned_at: datetime


class ConsentCreate(BaseModel):
    elderly_id: int
    granted_to_user_id: int
    consent_type: str = Field(..., max_length=60)
    is_granted: bool = True
    notes: Optional[str] = None


class ConsentOut(BaseModel):
    id: int
    elderly_id: int
    granted_to_user_id: int
    consent_type: str
    is_granted: bool
    notes: Optional[str] = None
    granted_at_utc: datetime
    revoked_at_utc: Optional[datetime] = None

    model_config = {"from_attributes": True}
