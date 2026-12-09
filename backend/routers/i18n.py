from datetime import datetime
from typing import Optional
from zoneinfo import available_timezones

from fastapi import APIRouter, HTTPException, Query, status

from backend.database import utcnow
from backend.services.timezone_service import (
    GLOBAL_REGIONS,
    format_dual_timezone,
)

router = APIRouter(prefix="/global", tags=["Global & Localization"])

SUPPORTED_LANGUAGES = [
    {"code": "en", "name": "English", "native_name": "English"},
    {"code": "te", "name": "Telugu", "native_name": "తెలుగు"},
    {"code": "hi", "name": "Hindi", "native_name": "हिन्दी"},
]


@router.get("/config")
def get_global_config():
    """Return supported languages, countries, timezones, date formats, and currencies."""
    return {
        "languages": SUPPORTED_LANGUAGES,
        "regions": GLOBAL_REGIONS,
        "date_formats": ["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"],
        "currencies": ["INR", "USD", "GBP", "CAD", "AUD", "EUR", "SGD", "AED"],
    }


@router.get("/dual-time")
def convert_dual_timezone(
    elderly_tz: str = Query(default="Asia/Kolkata"),
    viewer_tz: str = Query(default="America/New_York"),
    date_format: str = Query(default="DD/MM/YYYY"),
    utc_timestamp: Optional[str] = Query(default=None),
):
    """Demonstrate and compute UTC -> elderly local & remote family local time conversion."""
    valid_tzs = available_timezones()
    if elderly_tz not in valid_tzs or viewer_tz not in valid_tzs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid IANA timezone identifier.",
        )

    dt = utcnow()
    if utc_timestamp:
        try:
            dt = datetime.fromisoformat(utc_timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid ISO-8601 utc_timestamp format.",
            ) from exc

    return format_dual_timezone(dt, elderly_tz=elderly_tz, viewer_tz=viewer_tz, viewer_date_format=date_format)
