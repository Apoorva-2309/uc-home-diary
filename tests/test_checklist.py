"""Tests for the 'Just moved in?' checklist. Today fixed at 2026-12-12."""

from datetime import date, timedelta

import pytest

from diary.checklist import MOVE_IN_ITEMS, build_move_in_jobs, suggested_due
from diary.due import coming_up, status
from diary.model import ALLOWED_FIELDS, CATEGORIES, JobValidationError
from diary.state import apply_checklist, get_jobs

TODAY = date(2026, 12, 12)


def test_checklist_has_9_valid_items_with_offsets_within_90_days():
    assert len(MOVE_IN_ITEMS) == 9
    seen_keys = set()
    for entry in MOVE_IN_ITEMS:
        assert entry["key"] not in seen_keys
        seen_keys.add(entry["key"])
        assert entry["category"] in CATEGORIES
        assert isinstance(entry["weeks"], int)
        assert 0 <= entry["weeks"] <= 12
        assert entry["reason"].strip() != ""
        due = suggested_due(TODAY, entry["weeks"])
        assert TODAY <= due <= TODAY + timedelta(days=90)


def test_offset_0_and_offset_2_dates_and_statuses():
    jobs = build_move_in_jobs(["deep", "ro"], TODAY, TODAY)
    by_cat = {job["category"]: job for job in jobs}

    deep = by_cat["deep"]
    assert deep["date_done"] == ""
    assert deep["due"] == "2026-12-12"
    assert status(deep, TODAY) == "Suggested for today"

    ro = by_cat["ro"]
    assert ro["date_done"] == ""
    assert ro["due"] == "2026-12-26"
    assert status(ro, TODAY) == "Suggested in 14 days"


def test_apply_checklist_saves_only_ticked_items_and_joins_90_day_list():
    session: dict = {}
    saved = apply_checklist(session, ["deep", "ro", "plumb"], TODAY, TODAY)

    assert len(saved) == 3
    stored = get_jobs(session)
    assert len(stored) == 3
    assert [j["category"] for j in stored] == ["deep", "ro", "plumb"]

    for job in stored:
        assert job["date_done"] == ""
        assert job["reminder"] == "auto"
        assert set(job) <= set(ALLOWED_FIELDS)

    listed = coming_up(stored, TODAY)
    assert [j["category"] for j in listed] == ["deep", "ro", "plumb"]
    # Unticked keys are not saved.
    saved_cats = {j["category"] for j in stored}
    for unticked in ("pest", "elec", "ac", "chimney", "geyser", "tank"):
        assert unticked not in saved_cats


def test_empty_selection_saves_nothing():
    session: dict = {}
    saved = apply_checklist(session, [], TODAY, TODAY)
    assert saved == []
    assert get_jobs(session) == []


def test_future_move_in_date_is_rejected():
    session: dict = {}
    with pytest.raises(JobValidationError):
        apply_checklist(session, ["deep"], date(2026, 12, 13), TODAY)
    assert get_jobs(session) == []
