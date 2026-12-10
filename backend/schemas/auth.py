import re
from datetime import datetime
from typing import Literal, Optional
from zoneinfo import available_timezones

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.schemas.validators import normalize_phone_country_code


SUPPORTED_LANGUAGES = ("en", "te", "hi")
SELF_REGISTRABLE_ROLES = ("elderly", "family", "guardian", "caregiver", "doctor")
ALL_ROLES = ("super_admin", "home_admin", "elderly", "family", "guardian", "caregiver", "doctor")
SUPPORTED_DATE_FORMATS = ("DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD")
SUPPORTED_CURRENCIES = ("INR", "USD", "GBP", "CAD", "AUD", "EUR", "SGD", "AED")
_VALID_TIMEZONES = available_timezones()


class RoleOut(BaseModel):
    id: int
    name: str
    display_name: str
    description: Optional[str] = None

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: int
    role_id: int
    role_name: str
    role_display_name: str
    full_name: str
    email: EmailStr
    phone_country_code: str
    phone_number: str
    preferred_language: str
    country_code: str
    timezone: str
    date_format: str
    currency_code: str
    profile_photo_url: Optional[str] = None
    is_active: bool
    is_verified: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone_country_code: str = Field(default="+91")
    phone_number: str = Field(..., min_length=6, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    role_name: Literal["elderly", "family", "guardian", "caregiver", "doctor"] = "family"
    preferred_language: Literal["en", "te", "hi"] = "en"
    country_code: str = Field(default="IN", min_length=2, max_length=5)
    timezone: str = Field(default="Asia/Kolkata", min_length=2, max_length=64)
    date_format: Literal["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"] = "DD/MM/YYYY"
    currency_code: Literal["INR", "USD", "GBP", "CAD", "AUD", "EUR", "SGD", "AED"] = "INR"

    @field_validator("phone_country_code", mode="before")
    @classmethod
    def _validate_phone_country_code(cls, v: str) -> str:
        return normalize_phone_country_code(v)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        cleaned = re.sub(r"[\s\-()]", "", v)
        if not re.fullmatch(r"\d{6,15}", cleaned):
            raise ValueError("Phone number must contain 6 to 15 digits.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must include at least one letter and one number.")
        return v

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        if v not in _VALID_TIMEZONES:
            raise ValueError(f"Unsupported IANA timezone: {v}")
        return v

    @field_validator("country_code")
    @classmethod
    def normalize_country(cls, v: str) -> str:
        return v.strip().upper()


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=255, description="Email address or phone number")
    password: str = Field(..., min_length=1, max_length=128)


class SendLoginCodeResponse(BaseModel):
    message: str
    email_masked: str
    email_status: str
    dev_code_preview: Optional[str] = None


class VerifyLoginCodeRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=255)
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
    login_email_status: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    reset_token_preview: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class UpdatePreferencesRequest(BaseModel):
    preferred_language: Optional[Literal["en", "te", "hi"]] = None
    country_code: Optional[str] = Field(default=None, min_length=2, max_length=5)
    timezone: Optional[str] = Field(default=None, min_length=2, max_length=64)
    date_format: Optional[Literal["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"]] = None
    currency_code: Optional[Literal["INR", "USD", "GBP", "CAD", "AUD", "EUR", "SGD", "AED"]] = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in _VALID_TIMEZONES:
            raise ValueError(f"Unsupported IANA timezone: {v}")
        return v

    @field_validator("country_code")
    @classmethod
    def normalize_country(cls, v: Optional[str]) -> Optional[str]:
        return v.strip().upper() if v else None
