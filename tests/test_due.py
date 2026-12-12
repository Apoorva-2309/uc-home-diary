"""Due-date engine and job validation. Today is fixed. No Streamlit and no Groq."""

from datetime import date

import pytest

from diary.due import add_months, coming_up, prepare_job, status, timeline
from diary.model import ALLOWED_FIELDS, JobValidationError, parse_date

TODAY = date(2026, 12, 12)


def _job(category, date_done, **extra):
    raw = {"item": category, "category": category, "date_done": date_done}
    raw.update(extra)
    return prepare_job(raw, TODAY)


def _stored(category, date_done, due, **extra):
    job = {
        "item": category,
        "category": category,
        "date_done": date_done,
        "due": due,
        "reminder": extra.get("reminder", "auto"),
    }
    return job


def test_intervals_from_12_june_2026():
    six_months = ("ac", "ro", "wm", "chimney", "tank")
    twelve_months = ("fridge", "geyser", "deep", "sofa")
    for category in six_months:
        assert _job(category, "2026-06-12")["due"] == "2026-12-12"
    for category in twelve_months:
        assert _job(category, "2026-06-12")["due"] == "2027-06-12"
    assert _job("pest", "2026-06-12")["due"] == "2026-09-12"
    assert _job("thread", "2026-06-12")["due"] == "2026-07-03"
    assert _job("wax", "2026-06-12")["due"] == "2026-07-10"
    assert _job("manipedi", "2026-06-12")["due"] == "2026-07-10"
    assert _job("facial", "2026-06-12")["due"] == "2026-07-17"
    assert _job("hairspa", "2026-06-12")["due"] == "2026-07-24"
    assert _job("haircut", "2026-06-12")["due"] == "2026-07-31"


def test_no_interval_categories_have_no_reminder():
    for category in ("bath", "salon", "plumb", "elec", "carp", "other"):
        job = _job(category, "2026-06-12")
        assert job["due"] == ""
        assert status(job, TODAY) == "No reminder"
        assert coming_up([job], TODAY) == []


def test_reminder_overrides_category_interval():
    weekly = _job("ac", "2026-12-12", reminder="3w")
    assert weekly["due"] == "2027-01-02"
    assert status(weekly, TODAY) == "Not needed yet"
    assert coming_up([weekly], TODAY) == [weekly]

    silenced = _job("pest", "2026-06-12", reminder="off")
    assert silenced["due"] == ""
    assert status(silenced, TODAY) == "No reminder"
    assert coming_up([silenced], TODAY) == []


def test_future_date_done_is_rejected_and_not_rewritten():
    raw = {"item": "AC", "category": "ac", "date_done": "2026-12-13"}
    with pytest.raises(JobValidationError):
        prepare_job(raw, TODAY)
    assert raw["date_done"] == "2026-12-13"


def test_move_in_items_use_suggested_labels():
    today_item = prepare_job(
        {"item": "Deep clean", "category": "deep", "date_done": "", "due": "2026-12-12"},
        TODAY,
        move_in=True,
    )
    assert today_item["date_done"] == ""
    assert today_item["due"] == "2026-12-12"
    assert status(today_item, TODAY) == "Suggested for today"

    later = prepare_job(
        {"item": "Pest control", "category": "pest", "due": "2026-12-26"},
        TODAY,
        move_in=True,
    )
    assert later["date_done"] == ""
    assert status(later, TODAY) == "Suggested in 14 days"


def test_overdue_ac_is_on_the_90_day_list():
    job = _job("ac", "2026-05-12")
    assert job["due"] == "2026-11-12"
    assert status(job, TODAY) == "Overdue 30 days"
    assert coming_up([job], TODAY) == [job]


def test_month_window_status_and_90_day_membership():
    due_today = _stored("ac", "2026-12-01", "2026-12-12")
    due_soon = _stored("ac", "2026-12-01", "2027-01-01")
    due_inside_90 = _stored("ac", "2026-12-01", "2027-02-12")
    due_outside_90 = _stored("ac", "2026-12-01", "2027-06-12")

    assert status(due_today, TODAY) == "Due today"
    assert status(due_soon, TODAY) == "Due in 20 days"
    assert status(due_inside_90, TODAY) == "Not needed yet"
    assert coming_up([due_inside_90], TODAY) == [due_inside_90]
    assert status(due_outside_90, TODAY) == "Not needed yet"
    assert coming_up([due_outside_90], TODAY) == []


def test_week_window_for_thread_and_hair_spa():
    thread = _job("thread", "2026-11-24")
    assert thread["due"] == "2026-12-15"
    assert status(thread, TODAY) == "Due in 3 days"

    hairspa = _job("hairspa", "2026-11-09")
    assert hairspa["due"] == "2026-12-21"
    assert status(hairspa, TODAY) == "Not needed yet"
    assert coming_up([hairspa], TODAY) == [hairspa]


def test_missing_dates_are_unknown_and_off_the_list():
    job = _stored("ac", "", "")
    assert status(job, TODAY) == "Date unknown"
    assert coming_up([job], TODAY) == []


def test_90_day_list_is_soonest_first_across_categories():
    thread = _job("thread", "2026-11-24")
    ac = _job("ac", "2026-05-12")
    listed = coming_up([thread, ac], TODAY)
    assert [job["category"] for job in listed] == ["ac", "thread"]
    assert [job["due"] for job in listed] == ["2026-11-12", "2026-12-15"]


def test_timeline_window_and_today_marker():
    view = timeline(
        [
            _stored("ac", "2026-05-12", "2026-11-12"),
            _stored("ro", "2026-08-12", "2027-02-12"),
        ],
        TODAY,
    )
    assert view["today"] == TODAY
    assert date(2026, 11, 12) in view["markers"]
    assert date(2027, 2, 12) in view["markers"]
    assert date(2026, 5, 12) not in view["markers"]
    assert view["window_start"] == date(2026, 6, 12)
    assert view["window_end"] == date(2027, 6, 12)


def test_personal_and_price_fields_are_dropped():
    raw = {
        "item": "AC",
        "category": "ac",
        "date_done": "2026-12-01",
        "phone": "9999999999",
        "address": "12 Ring Road",
        "price": "500",
        "coupon": "SAVE",
        "invoice": "INV-1",
    }
    job = prepare_job(raw, TODAY)
    assert set(job) <= set(ALLOWED_FIELDS)
    for banned in ("phone", "address", "price", "coupon", "invoice"):
        assert banned not in job
    assert job["item"] == "AC"
    assert job["category"] == "ac"


def test_day_and_month_without_a_year_uses_the_latest_past_date():
    assert parse_date("12 Oct", TODAY) == date(2026, 10, 12)
    assert parse_date("12 Oct", TODAY) != date(2027, 10, 12)


def test_month_end_clamps_to_the_last_real_day():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
