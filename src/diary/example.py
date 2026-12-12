"""Example home fixture built relative to `today`. No Streamlit and no network."""

from __future__ import annotations

from datetime import date, timedelta

from diary.due import add_months, prepare_job


def example_jobs(today: date) -> list[dict]:
    """Return an 8-job example home with no personal or price data."""
    pest_target_due = today + timedelta(days=8)
    pest_done = add_months(pest_target_due, -3)

    raw_jobs = [
        {
            "item": "AC",
            "category": "ac",
            "date_done": add_months(today, -7),
            "done_by": "Urban Company",
            "professional_name": "Ravi",
            "reminder": "auto",
            "notes": "Jet-pump service and filter clean in living room.",
            "happily_again": True,
        },
        {
            "item": "RO",
            "category": "ro",
            "date_done": add_months(today, -4),
            "done_by": "Urban Company",
            "reminder": "auto",
            "notes": "Sediment and carbon filter check.",
            "happily_again": False,
        },
        {
            "item": "Pest control",
            "category": "pest",
            "date_done": pest_done,
            "done_by": "Urban Company",
            "warranty_end": today + timedelta(days=30),
            "reminder": "auto",
            "notes": "Kitchen and bathroom gel treatment.",
            "happily_again": False,
        },
        {
            "item": "Bathroom tap filter",
            "category": "plumb",
            "date_done": today - timedelta(days=14),
            "done_by": "Local plumber",
            "professional_name": "Imran",
            "reminder": "auto",
            "notes": "Cleaned aerator and replaced washer.",
            "happily_again": True,
        },
        {
            "item": "Fan wiring",
            "category": "elec",
            "date_done": today - timedelta(days=21),
            "done_by": "Urban Company",
            "reminder": "auto",
            "notes": "Replaced bedroom fan regulator.",
            "happily_again": False,
        },
        {
            "item": "Geyser",
            "category": "geyser",
            "date_done": add_months(today, -1),
            "done_by": "Urban Company",
            "reminder": "auto",
            "notes": "Annual descaling and thermostat check.",
            "happily_again": False,
        },
        {
            "item": "Threading",
            "category": "thread",
            "date_done": today - timedelta(days=18),
            "done_by": "Urban Company",
            "professional_name": "Priya",
            "reminder": "auto",
            "notes": "Eyebrow and upper lip.",
            "happily_again": True,
        },
        {
            "item": "Hair spa",
            "category": "hairspa",
            "date_done": today - timedelta(days=33),
            "done_by": "Urban Company",
            "professional_name": "Priya",
            "reminder": "auto",
            "notes": "Deep conditioning at home.",
            "happily_again": True,
        },
    ]
    return [prepare_job(raw, today) for raw in raw_jobs]
