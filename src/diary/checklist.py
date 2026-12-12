"""Fixed 'Just moved in?' checklist and suggested due dates. Plain Python."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from diary.due import prepare_job
from diary.model import JobValidationError

# 9 move-in items. Every offset is a whole number of weeks from 0 through 12
# so every suggested due date lands within 90 days of the move-in date.
MOVE_IN_ITEMS: tuple[dict, ...] = (
    {
        "key": "deep",
        "item": "Home deep clean",
        "category": "deep",
        "weeks": 0,
        "reason": "Clear dust and builders' residue before you unpack.",
    },
    {
        "key": "pest",
        "item": "Pest control",
        "category": "pest",
        "weeks": 1,
        "reason": "Easier to treat cupboards and drains before the kitchen fills up.",
    },
    {
        "key": "ro",
        "item": "RO purifier setup & filter check",
        "category": "ro",
        "weeks": 2,
        "reason": "Fresh filters ensure clean drinking water from the start.",
    },
    {
        "key": "plumb",
        "item": "Basic plumbing check",
        "category": "plumb",
        "weeks": 2,
        "reason": "Catch weeping taps, flush leaks, and loose joints early.",
    },
    {
        "key": "elec",
        "item": "Basic electrical check",
        "category": "elec",
        "weeks": 3,
        "reason": "Test sockets, MCBs, and heavy-appliance points before daily use.",
    },
    {
        "key": "ac",
        "item": "AC service",
        "category": "ac",
        "weeks": 4,
        "reason": "Clean filters and coils before running the AC every day.",
    },
    {
        "key": "chimney",
        "item": "Kitchen chimney clean",
        "category": "chimney",
        "weeks": 6,
        "reason": "Clear old grease left behind before regular cooking starts.",
    },
    {
        "key": "geyser",
        "item": "Geyser check & descaling",
        "category": "geyser",
        "weeks": 8,
        "reason": "Check the thermostat and heating element so hot water stays safe.",
    },
    {
        "key": "tank",
        "item": "Water tank cleaning",
        "category": "tank",
        "weeks": 10,
        "reason": "Flush loft or overhead tanks if you do not know when they were last cleaned.",
    },
)


def suggested_due(move_in_date: date, weeks: int) -> date:
    """Return the suggested due date for a checklist offset in weeks."""
    return move_in_date + timedelta(days=7 * weeks)


def build_move_in_jobs(
    selected_keys: Iterable[str],
    move_in_date: date,
    today: date,
) -> list[dict]:
    """Build validated diary jobs for only the ticked checklist items."""
    if move_in_date > today:
        raise JobValidationError("Move-in date cannot be in the future.")

    chosen = set(selected_keys)
    jobs: list[dict] = []
    for entry in MOVE_IN_ITEMS:
        if entry["key"] not in chosen:
            continue
        due = suggested_due(move_in_date, entry["weeks"])
        raw = {
            "item": entry["item"],
            "category": entry["category"],
            "date_done": "",
            "due": due.isoformat(),
            "reminder": "auto",
            "notes": entry["reason"],
            "happily_again": False,
        }
        jobs.append(prepare_job(raw, today, move_in=True))
    return jobs
