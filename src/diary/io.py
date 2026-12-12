"""JSON export and import. Restores the stored due date. No Streamlit."""

from __future__ import annotations

import json
from datetime import date

from diary.model import ALLOWED_FIELDS, JobValidationError, validate_job

SCHEMA_VERSION = 1


class DiaryImportError(ValueError):
    """The file is not a diary this app can load."""


def export_diary(jobs: list[dict]) -> str:
    """Serialise allowlisted fields only, including the stored due date."""
    payload = {
        "schema_version": SCHEMA_VERSION,
        "jobs": [_export_job(job) for job in jobs],
    }
    return json.dumps(payload, indent=2)


def import_diary(text: str, today: date) -> list[dict]:
    """Return validated jobs. A bad file raises DiaryImportError and writes nothing.

    Stored `due` is kept. It is not recalculated. A future date done rejects the file.
    """
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DiaryImportError("This file is not a diary.") from exc
    if not isinstance(payload, dict) or "schema_version" not in payload or "jobs" not in payload:
        raise DiaryImportError("This file is not a diary.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise DiaryImportError("This diary uses a schema this app does not read.")
    raw_jobs = payload.get("jobs")
    if not isinstance(raw_jobs, list):
        raise DiaryImportError("This file is not a diary.")

    restored: list[dict] = []
    for index, raw in enumerate(raw_jobs, start=1):
        if not isinstance(raw, dict):
            raise DiaryImportError(f"Job {index} is not a diary record.")
        cleaned = {key: raw[key] for key in ALLOWED_FIELDS if key in raw}
        move_in = not str(cleaned.get("date_done") or "").strip()
        try:
            restored.append(validate_job(cleaned, today, move_in=move_in))
        except JobValidationError as exc:
            raise DiaryImportError(f"Job {index}: {exc}") from exc
    return restored


def _export_job(job: dict) -> dict:
    exported = {}
    for key in ALLOWED_FIELDS:
        if key == "happily_again":
            exported[key] = bool(job.get(key))
        else:
            value = job.get(key, "")
            exported[key] = "" if value is None else value
    return exported
