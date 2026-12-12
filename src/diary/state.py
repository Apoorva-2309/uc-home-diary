"""Session diary mutations. Plain Python: accepts any dict-like session mapping."""

from __future__ import annotations

from collections.abc import Iterable, MutableMapping
from datetime import date

from diary.checklist import build_move_in_jobs
from diary.due import prepare_job
from diary.example import example_jobs

JOBS_KEY = "diary_jobs"


def get_jobs(session: MutableMapping) -> list[dict]:
    """Return the session job list, creating it if absent."""
    if JOBS_KEY not in session:
        session[JOBS_KEY] = []
    return list(session[JOBS_KEY])


def add_job(
    session: MutableMapping,
    raw: dict,
    today: date,
    *,
    move_in: bool = False,
) -> dict:
    """Validate, compute `due`, and append a job to the session list."""
    job = prepare_job(raw, today, move_in=move_in)
    jobs = list(session.get(JOBS_KEY, []))
    jobs.append(job)
    session[JOBS_KEY] = jobs
    return job


def edit_job(
    session: MutableMapping,
    index: int,
    raw: dict,
    today: date,
    *,
    move_in: bool | None = None,
) -> dict:
    """Validate, recalculate `due` from date done / reminder, and replace one job."""
    jobs = list(session.get(JOBS_KEY, []))
    if not 0 <= index < len(jobs):
        raise IndexError("Job index out of range.")
    existing = jobs[index]
    if move_in is None:
        raw_done = str(raw.get("date_done", "") or "").strip()
        move_in = (existing.get("date_done", "") == "") and (raw_done == "")
    updated = prepare_job(raw, today, move_in=move_in)
    jobs[index] = updated
    session[JOBS_KEY] = jobs
    return updated


def delete_job(session: MutableMapping, index: int) -> dict:
    """Remove and return one job from the session list."""
    jobs = list(session.get(JOBS_KEY, []))
    if not 0 <= index < len(jobs):
        raise IndexError("Job index out of range.")
    removed = jobs.pop(index)
    session[JOBS_KEY] = jobs
    return removed


def replace_with_example(session: MutableMapping, today: date) -> list[dict]:
    """Replace the session job list with the example home for `today`."""
    jobs = example_jobs(today)
    session[JOBS_KEY] = jobs
    return list(jobs)


def apply_checklist(
    session: MutableMapping,
    selected_keys: Iterable[str],
    move_in_date: date,
    today: date,
) -> list[dict]:
    """Save only ticked move-in items via `add_job(..., move_in=True)`."""
    planned = build_move_in_jobs(selected_keys, move_in_date, today)
    saved: list[dict] = []
    for job in planned:
        saved.append(add_job(session, job, today, move_in=True))
    return saved
