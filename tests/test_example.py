"""Example home fixture and session diary state tests. No Streamlit and no Groq."""

import ast
from datetime import date
from pathlib import Path

import pytest

from diary.due import coming_up, status, timeline
from diary.example import example_jobs
from diary.model import ALLOWED_FIELDS, JobValidationError
from diary.state import add_job, delete_job, edit_job, get_jobs, replace_with_example

TODAY = date(2026, 12, 12)


def test_example_home_matches_spec_for_2026_12_12():
    jobs = example_jobs(TODAY)
    assert len(jobs) == 8
    by_cat = {job["category"]: job for job in jobs}
    listed_cats = [job["category"] for job in coming_up(jobs, TODAY)]

    ac = by_cat["ac"]
    assert ac["date_done"] == "2026-05-12"
    assert ac["due"] == "2026-11-12"
    assert status(ac, TODAY) == "Overdue 30 days"
    assert ac["professional_name"] == "Ravi"
    assert ac["done_by"] == "Urban Company"
    assert ac["happily_again"] is True
    assert "ac" in listed_cats

    ro = by_cat["ro"]
    assert ro["date_done"] == "2026-08-12"
    assert ro["due"] == "2027-02-12"
    assert status(ro, TODAY) == "Not needed yet"
    assert "ro" in listed_cats

    pest = by_cat["pest"]
    assert pest["date_done"] == "2026-09-20"
    assert pest["due"] == "2026-12-20"
    assert pest["warranty_end"] == "2027-01-11"
    assert status(pest, TODAY) == "Due in 8 days"
    assert "pest" in listed_cats

    plumb = by_cat["plumb"]
    assert plumb["professional_name"] == "Imran"
    assert plumb["happily_again"] is True
    assert status(plumb, TODAY) == "No reminder"
    assert "plumb" not in listed_cats

    elec = by_cat["elec"]
    assert status(elec, TODAY) == "No reminder"
    assert "elec" not in listed_cats

    geyser = by_cat["geyser"]
    assert geyser["date_done"] == "2026-11-12"
    assert geyser["due"] == "2027-11-12"
    assert status(geyser, TODAY) == "Not needed yet"
    assert "geyser" not in listed_cats

    thread = by_cat["thread"]
    assert thread["date_done"] == "2026-11-24"
    assert thread["due"] == "2026-12-15"
    assert thread["professional_name"] == "Priya"
    assert thread["happily_again"] is True
    assert status(thread, TODAY) == "Due in 3 days"
    assert "thread" in listed_cats

    hairspa = by_cat["hairspa"]
    assert hairspa["date_done"] == "2026-11-09"
    assert hairspa["due"] == "2026-12-21"
    assert hairspa["professional_name"] == "Priya"
    assert hairspa["happily_again"] is True
    assert status(hairspa, TODAY) == "Not needed yet"
    assert "hairspa" in listed_cats

    assert listed_cats == ["ac", "thread", "pest", "hairspa", "ro"]

    for job in jobs:
        assert set(job) <= set(ALLOWED_FIELDS)
        for banned in ("phone", "address", "invoice", "price", "coupon"):
            assert banned not in job


def test_example_timeline_excludes_ac_done_but_includes_ac_due():
    jobs = example_jobs(TODAY)
    view = timeline(jobs, TODAY)
    assert view["today"] == TODAY
    assert view["window_start"] == date(2026, 6, 12)
    assert view["window_end"] == date(2027, 6, 12)
    ac_events = [e for e in view["events"] if e["category"] == "ac"]
    assert len(ac_events) == 1
    assert ac_events[0]["event"] == "Due"
    assert ac_events[0]["date"] == date(2026, 11, 12)


def test_state_add_edit_recalculates_due_and_delete():
    session: dict = {}
    assert get_jobs(session) == []

    saved = add_job(
        session,
        {
            "item": "Living room AC",
            "category": "ac",
            "date_done": "2026-06-12",
            "done_by": "Urban Company",
            "professional_name": "Ravi",
            "reminder": "auto",
            "notes": "Initial clean",
            "happily_again": True,
        },
        TODAY,
    )
    assert saved["due"] == "2026-12-12"
    assert len(get_jobs(session)) == 1

    # Editing date_done recalculates due.
    updated_date = edit_job(
        session,
        0,
        {**saved, "date_done": "2026-05-12", "notes": "Updated note"},
        TODAY,
    )
    assert updated_date["due"] == "2026-11-12"
    assert updated_date["notes"] == "Updated note"
    assert status(updated_date, TODAY) == "Overdue 30 days"

    # Editing reminder overrides interval and recalculates due.
    updated_reminder = edit_job(
        session,
        0,
        {**updated_date, "date_done": "2026-12-01", "reminder": "3w"},
        TODAY,
    )
    assert updated_reminder["due"] == "2026-12-22"

    # Turning reminder off clears due.
    silenced = edit_job(
        session,
        0,
        {**updated_reminder, "reminder": "off"},
        TODAY,
    )
    assert silenced["due"] == ""
    assert status(silenced, TODAY) == "No reminder"

    # Rejecting a future date_done leaves existing job intact.
    with pytest.raises(JobValidationError):
        edit_job(session, 0, {**silenced, "date_done": "2026-12-13"}, TODAY)
    assert get_jobs(session)[0]["date_done"] == "2026-12-01"

    removed = delete_job(session, 0)
    assert removed["item"] == "Living room AC"
    assert get_jobs(session) == []


def test_replace_with_example_replaces_existing_jobs():
    session: dict = {}
    add_job(
        session,
        {"item": "Chair", "category": "carp", "date_done": "2026-12-01"},
        TODAY,
    )
    loaded = replace_with_example(session, TODAY)
    assert len(loaded) == 8
    assert len(get_jobs(session)) == 8
    assert all(job["item"] != "Chair" for job in get_jobs(session))


def test_diary_package_never_imports_streamlit_or_groq():
    diary_dir = Path(__file__).resolve().parent.parent / "src" / "diary"
    for py_file in diary_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0].lower()
                    assert top not in {"streamlit", "groq"}, f"{top} imported in {py_file.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0].lower()
                assert top not in {"streamlit", "groq"}, f"{top} imported in {py_file.name}"
