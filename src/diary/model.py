"""Job fields and validation. No Streamlit and no network."""

from __future__ import annotations

import calendar
from datetime import date, datetime

CATEGORIES = (
    "ac",
    "ro",
    "wm",
    "fridge",
    "geyser",
    "chimney",
    "tank",
    "pest",
    "deep",
    "sofa",
    "bath",
    "salon",
    "thread",
    "wax",
    "facial",
    "hairspa",
    "haircut",
    "manipedi",
    "plumb",
    "elec",
    "carp",
    "other",
)

REMINDERS = ("auto", "3w", "4w", "6w", "8w", "3m", "6m", "12m", "off")

ALLOWED_FIELDS = (
    "item",
    "category",
    "date_done",
    "due",
    "done_by",
    "professional_name",
    "warranty_end",
    "reminder",
    "notes",
    "happily_again",
)

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


class JobValidationError(ValueError):
    """The job cannot be saved as given."""


def parse_date(value, today: date) -> date | None:
    """Parse a stored date or a day-and-month note.

    A day and month with no year becomes the latest occurrence that is not
    after `today`. A value that is not a date returns None.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    parts = text.replace(",", " ").split()
    if len(parts) not in (2, 3) or not parts[0].isdigit():
        return None
    month = _MONTHS.get(parts[1].lower())
    if month is None:
        return None
    day = int(parts[0])
    if not 1 <= day <= 31:
        return None
    if len(parts) == 3:
        if not parts[2].isdigit() or len(parts[2]) != 4:
            return None
        return _safe_date(int(parts[2]), month, day)
    this_year = _safe_date(today.year, month, day)
    if this_year is None:
        return None
    if this_year <= today:
        return this_year
    return _safe_date(today.year - 1, month, day)


def validate_job(raw: dict, today: date, *, move_in: bool = False) -> dict:
    """Return an allowlisted job. Does not mutate `raw` and does not set `due`."""
    if not isinstance(raw, dict):
        raise JobValidationError("A job must be a set of fields.")

    item = str(raw.get("item", "")).strip()
    if not item:
        raise JobValidationError("Item is required.")

    category = str(raw.get("category", "")).strip()
    if category not in CATEGORIES:
        raise JobValidationError("Category is not recognised.")

    reminder = raw.get("reminder", "auto")
    if reminder is None or reminder == "":
        reminder = "auto"
    reminder = str(reminder).strip()
    if reminder not in REMINDERS:
        raise JobValidationError("Reminder is not recognised.")

    date_done = _date_done(raw.get("date_done", ""), today, move_in=move_in)
    due = _optional_date(raw.get("due", ""), today, field="due")
    if move_in and not date_done and not due:
        raise JobValidationError("A move-in item needs a due date.")

    warranty_end = _optional_date(raw.get("warranty_end", ""), today, field="warranty end")

    return {
        "item": item,
        "category": category,
        "date_done": date_done,
        "due": due,
        "done_by": str(raw.get("done_by", "") or "").strip(),
        "professional_name": str(raw.get("professional_name", "") or "").strip(),
        "warranty_end": warranty_end,
        "reminder": reminder,
        "notes": str(raw.get("notes", "") or "").strip(),
        "happily_again": _yes(raw.get("happily_again", raw.get("I'd happily have this pro back", False))),
    }


def _date_done(value, today: date, *, move_in: bool) -> str:
    if value is None or str(value).strip() == "":
        if move_in:
            return ""
        raise JobValidationError("Date done is required.")
    parsed = parse_date(value, today)
    if parsed is None:
        raise JobValidationError("Date done is not a date.")
    if parsed > today:
        raise JobValidationError("Date done cannot be in the future.")
    return parsed.isoformat()


def _optional_date(value, today: date, *, field: str) -> str:
    if value is None or str(value).strip() == "":
        return ""
    parsed = parse_date(value, today)
    if parsed is None:
        raise JobValidationError(f"{field} is not a date.")
    return parsed.isoformat()


def _safe_date(year: int, month: int, day: int) -> date | None:
    if day > calendar.monthrange(year, month)[1]:
        return None
    return date(year, month, day)


def _yes(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"y", "yes", "true", "1"}
