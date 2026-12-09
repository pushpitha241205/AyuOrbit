from datetime import datetime, timezone
from typing import Any, Dict, List
from zoneinfo import ZoneInfo


GLOBAL_REGIONS: List[Dict[str, str]] = [
    {
        "country_code": "IN",
        "country_name": "India",
        "phone_code": "+91",
        "default_timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "currency_code": "INR",
    },
    {
        "country_code": "US",
        "country_name": "United States",
        "phone_code": "+1",
        "default_timezone": "America/New_York",
        "date_format": "MM/DD/YYYY",
        "currency_code": "USD",
    },
    {
        "country_code": "GB",
        "country_name": "United Kingdom",
        "phone_code": "+44",
        "default_timezone": "Europe/London",
        "date_format": "DD/MM/YYYY",
        "currency_code": "GBP",
    },
    {
        "country_code": "CA",
        "country_name": "Canada",
        "phone_code": "+1",
        "default_timezone": "America/Toronto",
        "date_format": "YYYY-MM-DD",
        "currency_code": "CAD",
    },
    {
        "country_code": "AU",
        "country_name": "Australia",
        "phone_code": "+61",
        "default_timezone": "Australia/Sydney",
        "date_format": "DD/MM/YYYY",
        "currency_code": "AUD",
    },
    {
        "country_code": "SG",
        "country_name": "Singapore",
        "phone_code": "+65",
        "default_timezone": "Asia/Singapore",
        "date_format": "DD/MM/YYYY",
        "currency_code": "SGD",
    },
    {
        "country_code": "AE",
        "country_name": "United Arab Emirates",
        "phone_code": "+971",
        "default_timezone": "Asia/Dubai",
        "date_format": "DD/MM/YYYY",
        "currency_code": "AED",
    },
]

_DATE_FORMAT_STRFTIME = {
    "DD/MM/YYYY": "%d/%m/%Y",
    "MM/DD/YYYY": "%m/%d/%Y",
    "YYYY-MM-DD": "%Y-%m-%d",
}


def ensure_utc(dt: datetime) -> datetime:
    """Attach UTC tzinfo if naive, or convert aware datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc_for_timezone(
    dt_utc: datetime,
    tz_name: str,
    date_format: str = "DD/MM/YYYY",
) -> Dict[str, Any]:
    """Convert a UTC datetime to a target IANA timezone and formatted display string."""
    utc_dt = ensure_utc(dt_utc)
    target_tz = ZoneInfo(tz_name)
    local_dt = utc_dt.astimezone(target_tz)
    date_fmt = _DATE_FORMAT_STRFTIME.get(date_format, "%d/%m/%Y")
    return {
        "utc_iso": utc_dt.isoformat(),
        "timezone": tz_name,
        "local_iso": local_dt.isoformat(),
        "formatted_date": local_dt.strftime(date_fmt),
        "formatted_time": local_dt.strftime("%I:%M %p"),
        "formatted_datetime": f"{local_dt.strftime(date_fmt)} {local_dt.strftime('%I:%M %p %Z')}",
    }


def format_dual_timezone(
    dt_utc: datetime,
    elderly_tz: str,
    viewer_tz: str,
    viewer_date_format: str = "DD/MM/YYYY",
) -> Dict[str, Any]:
    """Return both elderly person's local time and remote family viewer's local time."""
    return {
        "utc_iso": ensure_utc(dt_utc).isoformat(),
        "elderly_local": format_utc_for_timezone(dt_utc, elderly_tz, viewer_date_format),
        "viewer_local": format_utc_for_timezone(dt_utc, viewer_tz, viewer_date_format),
    }
