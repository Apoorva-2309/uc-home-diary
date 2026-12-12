"""Intervals, stored due dates, status, the 90-day list, and the timeline window."""

from __future__ import annotations

from datetime import date, timedelta

from diary.model import parse_date, validate_job

# (count, "w" or "m"). Missing key means no automatic interval.
CATEGORY_INTERVALS: dict[str, tuple[int, str]] = {
    "ac": (6, "m"),
    "ro": (6, "m"),
    "wm": (6, "m"),
    "fridge": (12, "m"),
    "geyser": (12, "m"),
    "chimney": (6, "m"),
    "tank": (6, "m"),
    "pest": (3, "m"),
    "deep": (12, "m"),
    "sofa": (12, "m"),
    "thread": (3, "w"),
    "wax": (4, "w"),
    "facial": (5, "w"),
    "hairspa": (6, "w"),
    "haircut": (7, "w"),
    "manipedi": (4, "w"),
}

REMINDER_INTERVALS: dict[str, tuple[int, str]] = {
    "3w": (3, "w"),
    "4w": (4, "w"),
    "6w": (6, "w"),
    "8w": (8, "w"),
    "3m": (3, "m"),
    "6m": (6, "m"),
    "12m": (12, "m"),
}

CATEGORY_LABELS: dict[str, str] = {
    "ac": "AC service",
    "ro": "RO purifier",
    "wm": "Washing machine",
    "fridge": "Fridge",
    "geyser": "Geyser",
    "chimney": "Kitchen chimney",
    "tank": "Water tank",
    "pest": "Pest control",
    "deep": "Home deep clean",
    "sofa": "Sofa cleaning",
    "bath": "Bathroom job",
    "salon": "Salon (general)",
    "thread": "Threading",
    "wax": "Waxing",
    "facial": "Facial",
    "hairspa": "Hair spa",
    "haircut": "Haircut",
    "manipedi": "Manicure / pedicure",
    "plumb": "Plumbing",
    "elec": "Electrical",
    "carp": "Carpentry",
    "other": "Other",
}

CATEGORY_WHY: dict[str, str] = {
    "ac": "AC servicing is typically twice a year so cooling holds through the hot months.",
    "ro": "RO filters are typically changed about every six months.",
    "wm": "A washing-machine service twice a year clears lint and checks the drum.",
    "fridge": "A fridge is usually serviced about once a year unless it is failing.",
    "geyser": "Geyser descaling is typically yearly so heating stays safe.",
    "chimney": "A kitchen chimney collects grease and is typically cleaned about twice a year.",
    "tank": "Overhead and underground water tanks are typically cleaned about twice a year.",
    "pest": "Pest treatment usually wears off in about three months, inside the 90-day window.",
    "deep": "A full home deep clean is typically yearly.",
    "sofa": "Sofa shampooing is typically yearly unless there is a stain or a move.",
    "bath": "A bathroom job is as-needed, so the diary does not invent a next date.",
    "salon": "A general salon visit has no single cycle. Threading, waxing, facial, hair spa, haircut, and manicure do.",
    "thread": "Threading is usually repeated about every three weeks.",
    "wax": "Waxing is usually repeated about every four weeks.",
    "facial": "A facial is usually repeated about every five weeks.",
    "hairspa": "A hair spa is usually repeated about every six weeks.",
    "haircut": "A haircut is usually repeated about every seven weeks.",
    "manipedi": "Manicure and pedicure are usually repeated about every four weeks.",
    "plumb": "A plumbing visit is usually a repair, not a repeating service.",
    "elec": "An electrical visit is usually a repair, not a repeating service.",
    "carp": "A carpentry visit is usually a one-off job.",
    "other": "Anything without a known repeat stays without an automatic due date.",
}

REMINDER_LABELS: dict[str, str] = {
    "auto": "Auto (category default)",
    "3w": "Every 3 weeks",
    "4w": "Every 4 weeks",
    "6w": "Every 6 weeks",
    "8w": "Every 8 weeks",
    "3m": "Every 3 months",
    "6m": "Every 6 months",
    "12m": "Every 12 months",
    "off": "Off",
}

_NO_LIST = ("No reminder", "Date unknown")


def add_months(day: date, months: int) -> date:
    """Add calendar months. A day that does not exist clamps to the month's end."""
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    if month == 12:
        following = date(year + 1, 1, 1)
    else:
        following = date(year, month + 1, 1)
    last_day = (following - timedelta(days=1)).day
    return date(year, month, min(day.day, last_day))


def active_interval(category: str, reminder: str) -> tuple[int, str] | None:
    """The interval that writes `due`. Off and a category with no cycle return None."""
    if reminder == "off":
        return None
    if reminder == "auto":
        return CATEGORY_INTERVALS.get(category)
    return REMINDER_INTERVALS.get(reminder)


def prepare_job(raw: dict, today: date, *, move_in: bool = False) -> dict:
    """Validate, then store `due` for a normal job. Does not mutate `raw`."""
    job = validate_job(raw, today, move_in=move_in)
    return assign_due(job)


def assign_due(job: dict) -> dict:
    """Write `due` from date done and the active interval.

    A move-in item has no date done, so its due date is left as stored.
    Reminder off, or Auto on a category with no interval, stores an empty due.
    """
    stored = dict(job)
    reminder = stored.get("reminder") or "auto"
    if reminder == "off":
        stored["due"] = ""
        return stored
    done = parse_date(stored.get("date_done"), date.min)
    if done is None:
        return stored
    interval = active_interval(stored.get("category", ""), reminder)
    if interval is None:
        stored["due"] = ""
        return stored
    count, unit = interval
    if unit == "w":
        due = done + timedelta(days=7 * count)
    else:
        due = add_months(done, count)
    stored["due"] = due.isoformat()
    return stored


def status(job: dict, today: date) -> str:
    """Status label for a stored job. Does not change the job."""
    raw_done = _raw(job.get("date_done"))
    raw_due = _raw(job.get("due"))
    done = parse_date(raw_done, today) if raw_done else None
    due = parse_date(raw_due, today) if raw_due else None
    if (raw_done and done is None) or (raw_due and due is None):
        return "Date unknown"
    if not raw_done and not raw_due:
        return "Date unknown"

    reminder = job.get("reminder") or "auto"
    if reminder == "off":
        return "No reminder"
    if not raw_done and due is not None:
        return _move_in_status(due, today)

    interval = active_interval(str(job.get("category", "")), reminder)
    if interval is None:
        return "No reminder"
    if due is None:
        return "Date unknown"
    return _dated_status(due, today, soon_days=7 if interval[1] == "w" else 30)


def coming_up(jobs: list[dict], today: date) -> list[dict]:
    """Overdue jobs and jobs due within 90 days, soonest first.

    No reminder and Date unknown stay off the list. Not needed yet stays on
    the list when the due date is still inside 90 days.
    """
    horizon = today + timedelta(days=90)
    selected = []
    for job in jobs:
        if status(job, today) in _NO_LIST:
            continue
        due = parse_date(_raw(job.get("due")), today)
        if due is None or due > horizon:
            continue
        selected.append(job)
    return sorted(selected, key=lambda job: parse_date(_raw(job.get("due")), today))


def timeline(jobs: list[dict], today: date) -> dict:
    """Dates and per-job events from 6 months back to 6 months ahead, plus today."""
    start = add_months(today, -6)
    end = add_months(today, 6)
    markers: list[date] = []
    events: list[dict] = []
    for job in jobs:
        job_status = status(job, today)
        for field, label in (("date_done", "Last done"), ("due", "Due")):
            parsed = parse_date(_raw(job.get(field)), today)
            if parsed is None or parsed < start or parsed > end:
                continue
            if parsed not in markers:
                markers.append(parsed)
            events.append(
                {
                    "item": str(job.get("item", "")),
                    "category": str(job.get("category", "")),
                    "event": label,
                    "date": parsed,
                    "status": job_status,
                }
            )
    return {
        "today": today,
        "window_start": start,
        "window_end": end,
        "markers": markers,
        "events": events,
    }


def _move_in_status(due: date, today: date) -> str:
    days = (due - today).days
    if days == 0:
        return "Suggested for today"
    if days > 0:
        return f"Suggested in {days} days"
    return f"Overdue {-days} days"


def _dated_status(due: date, today: date, *, soon_days: int) -> str:
    days = (due - today).days
    if days < 0:
        return f"Overdue {-days} days"
    if days == 0:
        return "Due today"
    if days <= soon_days:
        return f"Due in {days} days"
    return "Not needed yet"


def _raw(value) -> str:
    if value is None:
        return ""
    return str(value).strip()
