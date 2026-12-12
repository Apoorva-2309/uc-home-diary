"""Pick one helper route without a network call."""

from __future__ import annotations

import re
from datetime import date

ROUTES = ("safety", "covered", "self", "wait", "pro", "off_topic")

ROUTE_LABELS = {
    "safety": "Safety now",
    "covered": "Covered by warranty, go back to the original provider",
    "self": "Do it yourself or ask the caretaker",
    "wait": "It can wait",
    "pro": "Needs a professional",
    "off_topic": "",
}

SAFETY_LINE = "If anyone is in danger, call 112"

_SAFETY_PATTERNS = (
    r"gas smell",
    r"smell of gas",
    r"smell gas",
    r"\bsparks?\b",
    r"burning smell",
    r"\bsmoke\b",
    r"\bshock\b",
    r"water\b.{0,40}\bnear\b.{0,30}\b(?:socket|sockets|switch|switches)\b",
)

_HOME_HINTS: tuple[tuple[str, str], ...] = (
    (r"\bnot cooling\b|\bair\s*conditioner\b|\bac\b", "ac"),
    (r"\btap\b|\bdrip\b|\bplumb|\bleak\b", "plumb"),
    (r"\bgeyser\b", "geyser"),
    (r"\bsocket\b|\bswitch\b|\bwiring\b|\bfan\b|\belectric", "elec"),
    (r"\bro\b|\bpurifier\b", "ro"),
    (r"\bfridge\b", "fridge"),
    (r"\bwashing\b", "wm"),
    (r"\bchimney\b", "chimney"),
    (r"\btank\b", "tank"),
    (r"\bpest\b", "pest"),
    (r"\bhair\s*spa\b", "hairspa"),
    (r"\bthread", "thread"),
    (r"\bwax", "wax"),
    (r"\bfacial\b", "facial"),
    (r"\bhaircut\b", "haircut"),
    (r"\bsalon\b", "salon"),
    (r"\bsofa\b", "sofa"),
    (r"\bclean\b", "deep"),
)


def triage(text: str, jobs: list[dict] | None = None, today: date | None = None) -> dict:
    """Return one route. Safety is decided here, before any model call."""
    lowered = (text or "").lower()
    if _is_safety(lowered):
        return _answer(
            "safety",
            [
                "Get everyone away from the area if you can do that safely.",
                "Do not switch electrical appliances on or off.",
                SAFETY_LINE,
            ],
        )
    if _is_off_topic(lowered):
        return _answer(
            "off_topic",
            [],
            message="I can only help with something wrong at home, such as upkeep or a service at home.",
        )
    route = _home_route(lowered)
    steps = _steps_for(route)
    return _answer(route, steps)


def _answer(route: str, steps: list[str], message: str = "") -> dict:
    capped = [str(step).strip() for step in steps if str(step).strip()][:3]
    text = message
    if route == "safety" and SAFETY_LINE not in text:
        text = SAFETY_LINE if not text else f"{text} {SAFETY_LINE}"
    return {
        "route": route,
        "route_label": ROUTE_LABELS.get(route, ""),
        "steps": capped,
        "message": text,
        "trusted_pro": "",
    }


def _is_safety(lowered: str) -> bool:
    return any(re.search(pattern, lowered) for pattern in _SAFETY_PATTERNS)


def _is_off_topic(lowered: str) -> bool:
    if not lowered.strip():
        return True
    if _matched_category(lowered):
        return False
    home_words = (
        "tap", "drip", "leak", "ac", "cooling", "geyser", "socket", "switch",
        "pest", "hair", "thread", "fridge", "washing", "chimney", "tank",
        "plumber", "electric", "fan", "warranty", "bathroom", "kitchen",
        "sofa", "clean", "salon", "wax", "facial", "pipe", "drain", "appliance",
        "filter", "service", "repair", "not working", "broken",
    )
    if any(word in lowered for word in home_words):
        return False
    return True


def _home_route(lowered: str) -> str:
    if re.search(r"\b(myself|do it yourself|caretaker|how do i|replace the bulb|clean the filter)\b", lowered):
        return "self"
    if re.search(r"\bnot cooling\b|\bnot working\b|\bbroken\b|\bno power\b|\bburst\b|\bat all\b", lowered):
        return "pro"
    if re.search(r"\bdrip", lowered) and re.search(r"\b(slight|slightly|night|little|slow)\b", lowered):
        return "wait"
    if re.search(r"\b(slight|minor|small)\b.{0,40}\b(drip|leak)\b|\b(drip|leak)\b.{0,40}\b(slight|minor|night)\b", lowered):
        return "wait"
    return "wait"


def _steps_for(route: str) -> list[str]:
    if route == "self":
        return [
            "Turn the water or power off if you can do that safely.",
            "Try the simple check, or ask the caretaker.",
            "A professional is not needed yet.",
        ]
    if route == "pro":
        return [
            "Stop using the appliance if that is safe.",
            "Check who last did this job and whether you would have them back.",
            "A professional needs to look at it. Nothing is booked from this diary.",
        ]
    if route == "covered":
        return [
            "This still looks covered by the warranty.",
            "Go back to the original provider rather than starting again.",
            "Nothing is booked from this diary.",
        ]
    return [
        "Note when it happens and how often.",
        "Contain any water if a little is pooling.",
        "It can wait. A slight problem like this does not need a professional yet.",
    ]


def _matched_category(lowered: str) -> str | None:
    for pattern, category in _HOME_HINTS:
        if re.search(pattern, lowered):
            return category
    return None


def match_job(text: str, jobs: list[dict]) -> dict | None:
    """Pick the diary job the problem is about, if one is clear."""
    category = _matched_category((text or "").lower())
    if category is None:
        return None
    for job in jobs:
        if job.get("category") == category:
            return job
    return None


def warranty_active(job: dict | None, today: date) -> bool:
    if not job:
        return False
    raw = str(job.get("warranty_end") or "").strip()
    if not raw:
        return False
    try:
        end = date.fromisoformat(raw)
    except ValueError:
        return False
    return end >= today
