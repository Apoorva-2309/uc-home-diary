"""Choose rules or Groq for paste extraction and problem triage."""

from __future__ import annotations

from datetime import date

from ai.client import _as_object, complete
from ai.extract import SYSTEM as EXTRACT_SYSTEM
from ai.extract import user_message as extract_user_message
from ai.triage import SYSTEM as TRIAGE_SYSTEM
from ai.triage import user_message as triage_user_message
from diary.model import ALLOWED_FIELDS, parse_date
from rules.extract import extract_paste as rules_extract
from rules.triage import (
    ROUTE_LABELS,
    ROUTES,
    SAFETY_LINE,
    match_job,
    triage as rules_triage,
    warranty_active,
)

_BANNED = {"phone", "address", "price", "coupon", "invoice", "booking"}
_KEEP_RULES = {"wait", "self"}


def extract_paste(
    text: str,
    today: date,
    *,
    api_key: str | None = None,
    model: str | None = None,
    enabled: bool | str | None = None,
    client=None,
) -> dict:
    """Return a confirmable draft. Nothing is saved. Source is ai or rules."""
    payload = _ask(
        client,
        extract_user_message(text),
        EXTRACT_SYSTEM,
        api_key,
        model,
        enabled,
    )
    if isinstance(payload, dict) and _has_job_fields(payload):
        return {"source": "ai", "draft": _clean_draft(payload, today)}
    draft = rules_extract(text, today)
    if draft is not None:
        draft = _clean_draft(draft, today)
    return {"source": "rules", "draft": draft}


def triage_problem(
    text: str,
    jobs: list[dict],
    today: date,
    *,
    api_key: str | None = None,
    model: str | None = None,
    enabled: bool | str | None = None,
    client=None,
) -> dict:
    """Return one route. Safety and off-topic never call the model."""
    rules_result = rules_triage(text, jobs, today)
    if rules_result["route"] in {"safety", "off_topic"}:
        return _finish(rules_result, "rules", text, jobs, today)

    payload = _ask(
        client,
        triage_user_message(text, jobs, today.isoformat()),
        TRIAGE_SYSTEM,
        api_key,
        model,
        enabled,
    )
    model_route = _normalise_route(payload.get("route")) if isinstance(payload, dict) else None
    if model_route is None:
        return _finish(rules_result, "rules", text, jobs, today)

    if model_route == "pro" and rules_result["route"] in _KEEP_RULES:
        return _finish(rules_result, "rules", text, jobs, today)

    steps = payload.get("steps") if isinstance(payload, dict) else []
    if not isinstance(steps, list):
        steps = []
    chosen = {
        "route": model_route,
        "route_label": ROUTE_LABELS.get(model_route, ""),
        "steps": _cap(steps),
        "message": SAFETY_LINE if model_route == "safety" else "",
        "trusted_pro": "",
    }
    return _finish(chosen, "ai", text, jobs, today)


def _finish(result: dict, source: str, text: str, jobs: list[dict], today: date) -> dict:
    route = result["route"] if result["route"] in ROUTES else "off_topic"
    job = match_job(text, jobs)
    if route == "pro" and warranty_active(job, today):
        route = "covered"
    steps = _cap(result.get("steps") or [])
    message = str(result.get("message") or "")
    if route == "safety" and SAFETY_LINE not in message:
        message = f"{message} {SAFETY_LINE}".strip()
        if SAFETY_LINE not in " ".join(steps):
            steps = _cap([*steps, SAFETY_LINE])
    trusted = ""
    if route in {"pro", "covered"} and job and job.get("happily_again"):
        trusted = str(job.get("professional_name") or "").strip()
    return {
        "source": source,
        "route": route,
        "route_label": ROUTE_LABELS.get(route, ""),
        "steps": steps,
        "message": message,
        "trusted_pro": trusted,
    }


def _ask(client, user: str, system: str, api_key, model, enabled):
    try:
        if client is not None:
            payload = client.complete(
                user,
                system=system,
                api_key=api_key,
                model=model,
                enabled=enabled,
            )
        else:
            payload = complete(
                user,
                system=system,
                api_key=api_key,
                model=model,
                enabled=enabled,
            )
    except Exception:
        return None
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        try:
            return _as_object(payload)
        except Exception:
            return None
    return None


def _has_job_fields(payload: dict) -> bool:
    return any(str(payload.get(key) or "").strip() for key in ("item", "category", "date_done"))


def _clean_draft(raw: dict, today: date) -> dict:
    draft = {}
    for key, value in raw.items():
        if key in _BANNED or key not in ALLOWED_FIELDS:
            continue
        draft[key] = value
    done = parse_date(draft.get("date_done"), today)
    if done is None:
        if "date_done" in draft and str(draft.get("date_done") or "").strip():
            draft["date_done"] = ""
    elif done > today:
        draft["date_done"] = ""
    else:
        draft["date_done"] = done.isoformat()
    warranty = parse_date(draft.get("warranty_end"), today)
    if warranty is None:
        if str(draft.get("warranty_end") or "").strip():
            draft["warranty_end"] = ""
    else:
        draft["warranty_end"] = warranty.isoformat()
    notes = str(draft.get("notes") or "")
    if "joke" in notes.lower():
        draft["notes"] = ""
    return draft


def _normalise_route(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower().replace("-", "_")
    aliases = {
        "safety": "safety",
        "safety_now": "safety",
        "safety now": "safety",
        "covered": "covered",
        "warranty": "covered",
        "self": "self",
        "diy": "self",
        "do_it_yourself": "self",
        "wait": "wait",
        "it_can_wait": "wait",
        "pro": "pro",
        "professional": "pro",
        "needs_a_professional": "pro",
        "off_topic": "off_topic",
        "off topic": "off_topic",
    }
    return aliases.get(text)


def _cap(steps: list) -> list[str]:
    cleaned = []
    for step in steps:
        text = str(step).strip()
        if text:
            cleaned.append(text)
        if len(cleaned) == 3:
            break
    return cleaned
