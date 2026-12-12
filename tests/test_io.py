"""JSON export and import. No browser and no Groq."""

import json
from datetime import date

import pytest

from diary.example import example_jobs
from diary.io import DiaryImportError, export_diary, import_diary

TODAY = date(2026, 12, 12)


def test_export_then_import_returns_the_same_jobs():
    jobs = example_jobs(TODAY)
    jobs.append(
        {
            "item": "Pest control",
            "category": "pest",
            "date_done": "",
            "due": "2026-12-20",
            "done_by": "",
            "professional_name": "",
            "warranty_end": "",
            "reminder": "auto",
            "notes": "Suggested after moving in.",
            "happily_again": False,
        }
    )
    restored = import_diary(export_diary(jobs), TODAY)
    assert restored == jobs
    assert restored[-1]["date_done"] == ""
    assert restored[-1]["due"] == "2026-12-20"
    assert restored[0]["due"] == jobs[0]["due"]


def test_phone_and_address_are_stripped_on_import():
    payload = {
        "schema_version": 1,
        "jobs": [
            {
                "item": "AC",
                "category": "ac",
                "date_done": "2026-10-12",
                "due": "2027-04-12",
                "done_by": "Urban Company",
                "professional_name": "Ravi",
                "warranty_end": "2026-11-11",
                "reminder": "auto",
                "notes": "",
                "happily_again": True,
                "phone": "9999999999",
                "address": "12 Ring Road",
            }
        ],
    }
    restored = import_diary(json.dumps(payload), TODAY)
    assert "phone" not in restored[0]
    assert "address" not in restored[0]
    assert restored[0]["professional_name"] == "Ravi"
    assert restored[0]["due"] == "2027-04-12"


def test_wrong_schema_version_and_plain_text_are_rejected():
    with pytest.raises(DiaryImportError, match="schema"):
        import_diary(json.dumps({"schema_version": 99, "jobs": []}), TODAY)
    with pytest.raises(DiaryImportError, match="not a diary"):
        import_diary("this is plain text", TODAY)
    with pytest.raises(DiaryImportError, match="not a diary"):
        import_diary(json.dumps({"hello": "world"}), TODAY)


def test_future_date_done_rejects_the_file():
    payload = {
        "schema_version": 1,
        "jobs": [
            {
                "item": "AC",
                "category": "ac",
                "date_done": "2026-12-13",
                "due": "2027-06-13",
                "reminder": "auto",
                "happily_again": False,
            }
        ],
    }
    with pytest.raises(DiaryImportError, match="future"):
        import_diary(json.dumps(payload), TODAY)
