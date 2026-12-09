"""Normalisers for booking fields. Imports nothing from Parakh, so models can use it."""

from __future__ import annotations

import re
from datetime import date

_TIME = re.compile(r"([0-9]{1,2})[:.]([0-9]{2})")
_PHONE_OK = re.compile(r"\+?[0-9 ()\-.]*")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class FieldError(ValueError):
    """Raised when a booking field is malformed."""


def normalize_phone(value: str) -> str:
    """Keep digits, drop a leading 91 (12 digits) or 0 (11 digits); need exactly 10."""
    if _PHONE_OK.fullmatch(value.strip()) is None:
        raise FieldError(f"phone has characters other than digits and separators: {value!r}")
    digits = "".join(c for c in value if c in "0123456789")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10:
        raise FieldError(f"phone must be exactly 10 digits: {value!r}")
    return digits


def normalize_time(value: str) -> str:
    """Accept H:MM, HH:MM, H.MM or HH.MM in 24-hour time; return HH:MM."""
    m = _TIME.fullmatch(value.strip())
    if m is None or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise FieldError(f"time must be HH:MM, 24-hour: {value!r}")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def normalize_date(value: str) -> str:
    """Accept YYYY-MM-DD only, and only a real date; return it unchanged."""
    if _DATE.fullmatch(value) is None:
        raise FieldError(f"date must be YYYY-MM-DD: {value!r}")
    try:
        date.fromisoformat(value)
    except ValueError as e:
        raise FieldError(f"date is not a real date: {value!r}") from e
    return value
