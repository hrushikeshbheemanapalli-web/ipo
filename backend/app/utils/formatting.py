"""Indian currency (INR), date, and Asia/Kolkata timezone utilities."""

from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    """Return current timezone-aware datetime in Asia/Kolkata."""
    return datetime.now(IST)


def to_ist(dt: Optional[datetime]) -> Optional[datetime]:
    """Convert naive (assumed UTC) or aware datetime to Asia/Kolkata."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo("UTC")).astimezone(IST)
    return dt.astimezone(IST)


def format_indian_number(value: Optional[float], decimals: int = 2) -> str:
    """Format a number using the Indian numbering system (12,34,567.89)."""
    if value is None:
        return "Unavailable"

    sign = "-" if value < 0 else ""
    abs_val = abs(float(value))
    formatted = f"{abs_val:.{decimals}f}"
    integer_part, dot, frac_part = formatted.partition(".")

    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        integer_part = ",".join(groups) + "," + last_three

    if decimals == 0:
        return f"{sign}{integer_part}"
    return f"{sign}{integer_part}{dot}{frac_part}"


def format_inr(value: Optional[float], decimals: int = 2) -> str:
    """Format an amount in INR (₹) with Indian comma grouping."""
    if value is None:
        return "Unavailable"
    sign = "-" if value < 0 else ""
    number_str = format_indian_number(abs(value), decimals=decimals)
    return f"{sign}₹{number_str}"


def format_indian_date(value: Optional[date | datetime]) -> str:
    """Format a date in Indian style (DD MMM YYYY)."""
    if value is None:
        return "Unavailable"
    if isinstance(value, datetime):
        value = to_ist(value).date()  # type: ignore[union-attr]
    return value.strftime("%d %b %Y")
