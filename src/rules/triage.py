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
    (r"\bcockroach", "pest"),
    (r"\btermite", "pest"),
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
    """Return one route from the built-in rules."""
    lowered = (text or "").lower()
    tripping = _tripping_danger(lowered)
    if tripping is not None:
        return _with_service(tripping, lowered)
    if _is_safety(lowered):
        return _with_service(
            _answer(
                "safety",
                [
                    "Get everyone away from the area if you can do that safely.",
                    "Do not switch electrical appliances on or off.",
                    SAFETY_LINE,
                ],
            ),
            lowered,
        )
    scenario = _match_scenario(lowered, jobs or [], today)
    if scenario is not None:
        return _with_service(scenario, lowered)
    if _is_off_topic(lowered):
        return _with_service(
            _answer(
                "off_topic",
                [],
                message="I can only help with something wrong at home, such as upkeep or a service at home.",
            ),
            lowered,
        )
    route = _home_route(lowered)
    steps = _steps_for(route)
    return _with_service(_answer(route, steps), lowered)


def service_for(text: str) -> str:
    """Name the trade for this problem. Empty when nothing specific matches."""
    lowered = (text or "").lower()
    if re.search(r"\bgas\b", lowered):
        return "Gas safety"
    if re.search(r"\b(rash|allerg)", lowered):
        return "Doctor"
    if re.search(r"cockroach|termite|\bpest\b", lowered):
        return "Pest control"
    if re.search(r"\bmcb\b|power trip|tripping|\bwiring\b|\bsparks?\b|\bshock\b|\belectric", lowered):
        return "Electrician"
    if re.search(r"\bfridge\b", lowered):
        return "Fridge repair"
    if re.search(r"\bwashing\b", lowered):
        return "Washing machine repair"
    if re.search(r"\bro\b|\bpurifier\b|tastes odd|tastes strange|bad taste", lowered):
        return "RO repair"
    if re.search(r"\bgeyser\b", lowered):
        return "Geyser repair"
    if re.search(r"\bchimney\b", lowered):
        return "Chimney repair"
    if re.search(r"\bair\s*conditioner\b|\bac\b|not cooling", lowered):
        return "AC repair"
    if re.search(r"\bleak\b|\bdrain\b|\btap\b|\bplumb|ceiling|\bdrip", lowered):
        return "Plumber"
    return ""


def _with_service(result: dict, lowered: str) -> dict:
    if not result.get("service"):
        result["service"] = service_for(lowered)
    return result


def _tripping_danger(lowered: str) -> dict | None:
    """A breaker problem with burning or sparks is a safety case."""
    if not re.search(r"\bmcb\b|keeps tripping|power trip|\bwiring\b", lowered):
        return None
    if not re.search(r"burn|\bsparks?\b", lowered):
        return None
    return _answer(
        "safety",
        [
            "If you smell burning or see sparks, switch off the main and keep away.",
            "Do not reset the breaker.",
            "Keep everyone away from the board.",
        ],
        service="Electrician",
    )


def _match_scenario(lowered: str, jobs: list[dict], today: date | None) -> dict | None:
    """Specific problems with their own route and at most three steps."""
    if re.search(r"\b(rash|allerg)", lowered) and re.search(
        r"\b(salon|facial|wax|hair|service)\b", lowered
    ):
        return _answer(
            "self",
            [
                "Stop and wash the area with plain water.",
                "Do not continue the service or put anything else on the skin.",
                "If the rash spreads, see a doctor.",
            ],
        )
    if re.search(r"cockroach", lowered):
        job = match_job(lowered, jobs)
        if today is not None and warranty_active(job, today):
            return _answer(
                "covered",
                [
                    "This still looks covered by the warranty.",
                    "Go back to whoever did the pest control.",
                    "Keep food sealed until they come back.",
                ],
            )
        return _answer(
            "pro",
            [
                "Note where you see them and roughly how many.",
                "Keep food sealed.",
                "Pest control may need a follow-up.",
            ],
        )
    cases: tuple[tuple[str, str, list[str]], ...] = (
        (
            r"ceiling",
            "pro",
            [
                "Catch the water and move things out of the way.",
                "Stay clear if it is near a switch or socket.",
                "Someone needs to find the source.",
            ],
        ),
        (
            r"\bmcb\b|keeps tripping|power trip|\bwiring\b",
            "pro",
            [
                "Leave the breaker off if it trips again straight away.",
                "Unplug what was running on that circuit.",
                "An electrician needs to look.",
            ],
        ),
        (
            r"fridge.{0,40}not cooling|not cooling.{0,40}fridge",
            "pro",
            [
                "Keep the fridge door closed.",
                "Check the plug only if you can do that safely.",
                "A fridge that is not cooling needs repair.",
            ],
        ),
        (
            r"not draining|won'?t drain|will not drain",
            "pro",
            [
                "Do not start another wash.",
                "Check the filter only if you can reach it safely.",
                "A machine that will not drain needs repair.",
            ],
        ),
        (
            r"tastes odd|tastes strange|bad taste",
            "pro",
            [
                "Stop drinking that water until it tastes normal.",
                "Note when the filter was last changed.",
                "The purifier needs a check.",
            ],
        ),
        (
            r"geyser.{0,40}not heating|not heating.{0,40}geyser",
            "pro",
            [
                "Switch the geyser off.",
                "Do not open the cover.",
                "A geyser that will not heat needs repair.",
            ],
        ),
        (
            r"chimney.{0,40}(oil|drip|grease)|(oil|grease).{0,40}chimney",
            "pro",
            [
                "Wipe the oil so it cannot fall onto the flame.",
                "Stop using the chimney until it is cleaned.",
                "A greasy chimney needs a professional clean.",
            ],
        ),
        (
            r"termite",
            "pro",
            [
                "Do not sand or disturb the wood.",
                "Note which pieces are affected.",
                "Termites need a professional.",
            ],
        ),
        (
            r"blocked drain|drain is blocked|drain.{0,20}blocked",
            "pro",
            [
                "Stop running more water into that drain.",
                "Note whether other drains are slow too.",
                "A blocked drain needs a plumber.",
            ],
        ),
        (
            r"(\bac\b|air\s*conditioner).{0,40}drip|drip.{0,30}indoor",
            "pro",
            [
                "Switch the AC off.",
                "Put a bucket under the drip.",
                "Indoor water from an AC needs repair.",
            ],
        ),
    )
    for pattern, route, steps in cases:
        if re.search(pattern, lowered):
            return _answer(route, steps)
    return None


def _answer(route: str, steps: list[str], message: str = "", service: str = "") -> dict:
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
        "service": service,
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
        "ceiling", "mcb", "tripping", "termite", "cockroach", "rash", "allergy",
        "oil", "indoor",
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
            "A professional needs to look at it.",
        ]
    if route == "covered":
        return [
            "This still looks covered by the warranty.",
            "Go back to the original provider rather than starting again.",
            "Take the warranty date with you.",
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
