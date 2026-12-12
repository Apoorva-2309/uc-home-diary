"""Paste a note into a job draft without a network call."""

from __future__ import annotations

import re
from datetime import date, timedelta

from diary.model import parse_date

_CATEGORY_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bhair\s*spa\b", "hairspa"),
    (r"\bair\s*conditioner\b|\bac\b", "ac"),
    (r"\bro\b|\bpurifier\b", "ro"),
    (r"\bwashing\s*machine\b|\bwashing\b", "wm"),
    (r"\bfridge\b|\brefrigerator\b", "fridge"),
    (r"\bgeyser\b", "geyser"),
    (r"\bchimney\b", "chimney"),
    (r"\btank\b", "tank"),
    (r"\bpest\b", "pest"),
    (r"\bdeep\s*clean\b", "deep"),
    (r"\bsofa\b", "sofa"),
    (r"\bthread", "thread"),
    (r"\bwax", "wax"),
    (r"\bfacial\b", "facial"),
    (r"\bhair\s*cut\b|\bhaircut\b", "haircut"),
    (r"\bmani|\bpedi", "manipedi"),
    (r"\btap\b|\bplumb|\bdrip", "plumb"),
    (r"\bsocket\b|\bswitch\b|\bwiring\b|\belectric", "elec"),
    (r"\bcarpent", "carp"),
    (r"\bsalon\b", "salon"),
    (r"\bbathroom\b", "bath"),
)


def extract_paste(text: str, today: date) -> dict | None:
    """Return allowlisted draft fields, or None when the note is not a job."""
    if not text or not str(text).strip():
        return None
    raw = str(text).strip()
    lowered = raw.lower()
    if _is_only_instructions(lowered):
        return None

    category = _category(lowered)
    done = _date_done(raw, today)
    if category is None and done is None and "warranty" not in lowered:
        return None

    professional, done_by = _people(raw)
    warranty_end = ""
    if done is not None:
        warranty_days = _warranty_days(lowered)
        if warranty_days is not None:
            warranty_end = (done + timedelta(days=warranty_days)).isoformat()

    item = _item(raw, category)
    draft = {
        "item": item,
        "category": category or "other",
        "date_done": "" if done is None or done > today else done.isoformat(),
        "due": "",
        "done_by": done_by,
        "professional_name": professional,
        "warranty_end": warranty_end,
        "reminder": "auto",
        "notes": "",
        "happily_again": False,
    }
    if not item and category is None:
        return None
    return draft


def _is_only_instructions(lowered: str) -> bool:
    home = re.search(
        r"\b(ac|tap|geyser|pest|ro|fridge|salon|thread|wax|plumb|socket|service|warranty|clean)\b",
        lowered,
    )
    instruction = re.search(r"\b(ignore|joke|poem|weather)\b", lowered)
    return instruction is not None and home is None


def _category(lowered: str) -> str | None:
    for pattern, key in _CATEGORY_PATTERNS:
        if re.search(pattern, lowered):
            return key
    return None


def _item(text: str, category: str | None) -> str:
    match = re.match(r"\s*([A-Za-z][A-Za-z ]{0,40}?)\s+done\b", text, flags=re.IGNORECASE)
    if match:
        return " ".join(match.group(1).split())
    names = {
        "ac": "AC",
        "ro": "RO",
        "wm": "Washing machine",
        "fridge": "Fridge",
        "geyser": "Geyser",
        "chimney": "Chimney",
        "tank": "Water tank",
        "pest": "Pest control",
        "deep": "Deep clean",
        "sofa": "Sofa",
        "thread": "Threading",
        "wax": "Waxing",
        "facial": "Facial",
        "hairspa": "Hair spa",
        "haircut": "Haircut",
        "manipedi": "Manicure and pedicure",
        "plumb": "Plumbing",
        "elec": "Electrical",
        "carp": "Carpentry",
        "salon": "Salon",
        "bath": "Bathroom",
        "other": "Other",
    }
    return names.get(category or "", "")


def _people(text: str) -> tuple[str, str]:
    match = re.search(
        r"\bby\s+([A-Z][\w.'-]*(?:\s+[A-Z][\w.'-]*)?)\s+from\s+([^,\n]+)",
        text,
    )
    if match:
        return match.group(1).strip(), match.group(2).strip().rstrip(".")
    by_only = re.search(r"\bby\s+([A-Z][\w.'-]*(?:\s+[A-Z][\w.'-]*)?)", text)
    if by_only:
        return by_only.group(1).strip(), ""
    return "", ""


def _warranty_days(lowered: str) -> int | None:
    match = re.search(r"(\d+)\s*-?\s*day\s+warranty", lowered)
    if not match:
        return None
    return int(match.group(1))


def _date_done(text: str, today: date) -> date | None:
    numeric = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    if numeric:
        day, month, year = (int(numeric.group(1)), int(numeric.group(2)), int(numeric.group(3)))
        try:
            return date(year, month, day)
        except ValueError:
            return None
    written = re.search(r"\b(\d{1,2}\s+[A-Za-z]{3,9}(?:\s+\d{4})?)\b", text)
    if written:
        parsed = parse_date(written.group(1), today)
        if parsed is not None:
            return parsed
    lowered = text.lower()
    if re.search(r"\byesterday\b", lowered):
        return today - timedelta(days=1)
    weeks = re.search(r"\b(\d+)\s+weeks?\s+ago\b", lowered)
    if weeks:
        return today - timedelta(days=7 * int(weeks.group(1)))
    days = re.search(r"\b(\d+)\s+days?\s+ago\b", lowered)
    if days:
        return today - timedelta(days=int(days.group(1)))
    return None
