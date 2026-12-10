import re


def normalize_phone_country_code(value: str) -> str:
    """Normalize international dialing prefix (e.g. '91', '0091', ' +91 ') to '+91'."""
    cleaned = re.sub(r"[\s\-()]", "", str(value or ""))
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if cleaned and not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    if not re.fullmatch(r"\+\d{1,4}", cleaned):
        raise ValueError("Country code must be '+' followed by 1 to 4 digits (e.g. +91 or +1).")
    return cleaned
