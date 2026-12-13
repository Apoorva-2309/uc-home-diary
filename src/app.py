"""UC Home Diary — Streamlit UI (composition root)."""

from __future__ import annotations

from datetime import date, datetime
import html
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import altair as alt
from dotenv import load_dotenv
import pandas as pd
import streamlit as st

from ai.guardrails import extract_paste, triage_problem
from diary.checklist import MOVE_IN_ITEMS, suggested_due
from diary.io import DiaryImportError, export_diary, import_diary
from diary.due import (
    CATEGORY_LABELS,
    CATEGORY_WHY,
    coming_up,
    prepare_job,
    status,
    timeline,
)
from diary.model import CATEGORIES, REMINDERS, JobValidationError, parse_date
from diary.state import (
    JOBS_KEY,
    add_job,
    apply_checklist,
    delete_job,
    edit_job,
    get_jobs,
    replace_with_example,
)

# Last done is always teal. Next due follows the job status.
_LAST_DONE = "#111111"
_OVERDUE_OR_DUE = "#D93025"
_DUE_SOON = "#B26A00"
_NOT_NEEDED = "#6B6B6B"
_NO_REMINDER = "#9E9E9E"
_MUTED = "#9E9E9E"
_SAFETY_LINE = "If anyone is in danger, call 112"
_PASTE_HINT = (
    "Paste a booking confirmation, invoice text "
    "or a note like 'AC service done 12 Oct by Ravi from Urban Company, 30-day warranty'. "
    "Don't paste addresses or phone numbers."
)

_CARD_TITLES = {
    "safety": "Act now",
    "covered": "Covered by warranty: go back to whoever did the job",
    "self": "Do it yourself or ask the caretaker",
    "wait": "It can wait",
    "pro": "Needs a professional",
    "off_topic": "I can only help with home upkeep",
}
_CARD_HEADLINES = {
    "safety": "Safety now. Make the area safe before you try to fix anything.",
    "covered": "Covered by warranty, go back to the original provider.",
    "self": "Do it yourself or ask the caretaker. A professional is not needed yet.",
    "wait": "It can wait. A slight problem like this does not need a professional yet.",
    "pro": "Needs a professional.",
    "off_topic": "I can only help with something wrong at home, such as upkeep or a service at home.",
}
_WATCH_LINES = {
    "safety": "Watch the area from a safe distance. Do not switch anything on or off.",
    "covered": "Watch the warranty end date, and go back to whoever did the job.",
    "self": "Watch whether the simple check fixes it.",
    "wait": "Watch whether it gets worse, happens all the time, or starts to smell or spark.",
    "pro": "Watch whether it stops working completely. This diary does not book a visit.",
    "off_topic": "This diary only watches home upkeep and at-home services.",
}

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

_MARKER_COLOURS = {
    "Last done": _LAST_DONE,
    "Overdue or due": _OVERDUE_OR_DUE,
    "Due soon": _DUE_SOON,
    "Not needed yet": _NOT_NEEDED,
}
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_PLAIN_CYCLE = {
    "ac": "ACs usually need a service every 6 months",
    "ro": "RO filters are usually changed about every 6 months",
    "wm": "A washing machine is usually serviced about every 6 months",
    "fridge": "A fridge is usually serviced about once a year",
    "geyser": "A geyser is usually descaled about once a year",
    "chimney": "A kitchen chimney is usually cleaned about every 6 months",
    "tank": "A water tank is usually cleaned about every 6 months",
    "pest": "Pest treatment usually wears off in about 3 months",
    "deep": "A full home clean is usually once a year",
    "sofa": "Sofa cleaning is usually once a year",
    "bath": "A bathroom job is done when you need it",
    "salon": "This visit has no fixed repeat",
    "thread": "Threading is usually repeated about every 3 weeks",
    "wax": "Waxing is usually repeated about every 4 weeks",
    "facial": "A facial is usually repeated about every 5 weeks",
    "hairspa": "A hair spa is usually repeated about every 6 weeks",
    "haircut": "A haircut is usually repeated about every 7 weeks",
    "manipedi": "A manicure or pedicure is usually repeated about every 4 weeks",
    "plumb": "A plumbing visit is usually a one-off repair",
    "elec": "An electrical visit is usually a one-off repair",
    "carp": "A carpentry visit is usually a one-off job",
    "other": "This has no usual repeat",
}
_PASTE_EXAMPLE = "AC service done 12 Oct by Ravi from Urban Company, 30-day warranty"
_HELP_EXAMPLES = (
    "AC not cooling at all",
    "Bathroom tap drips slightly at night",
    "I smell gas near the geyser",
)


def _due_swatch(status_label: str) -> str:
    """Colour bucket for a next-due marker."""
    if status_label.startswith("Overdue") or status_label in {"Due today", "Suggested for today"}:
        return "Overdue or due"
    if status_label.startswith("Due in") or status_label.startswith("Suggested in"):
        return "Due soon"
    return "Not needed yet"


def _status_badge_html(status_label: str) -> str:
    """Render an inline status pill with colour plus text."""
    if status_label.startswith("Overdue") or status_label in {"Due today", "Suggested for today"}:
        colour = _OVERDUE_OR_DUE
    elif status_label.startswith("Due in") or status_label.startswith("Suggested in"):
        colour = _DUE_SOON
    elif status_label == "Not needed yet":
        colour = _NOT_NEEDED
    else:
        colour = _NO_REMINDER

    safe = html.escape(status_label)
    return (
        f'<span style="display:inline-flex;align-items:center;gap:0.4rem;'
        f'padding:0.15rem 0.55rem;border-radius:999px;background:#FFFFFF;color:{colour};'
        f'font-size:0.85rem;font-weight:600;border:1px solid {colour};">'
        f'<span style="width:8px;height:8px;border-radius:50%;background:{colour};'
        f'display:inline-block;"></span>{safe}</span>'
    )


def _render_timeline(jobs: list[dict], today: date) -> None:
    if not jobs:
        return

    view = timeline(jobs, today)
    start_iso = view["window_start"].isoformat()
    end_iso = view["window_end"].isoformat()
    today_iso = view["today"].isoformat()

    events = view["events"]
    if not events:
        st.info("None of your saved dates fall within the 6-month window around today.")
        return

    rows = []
    for index, event in enumerate(events):
        last_done, next_due = _timeline_dates(event, jobs, today)
        rows.append(
            {
                "row_id": index,
                "item": event["item"],
                "kind": "Last done" if event["event"] == "Last done" else "Next due",
                "swatch": "Last done" if event["event"] == "Last done" else _due_swatch(event["status"]),
                "date": event["date"].isoformat(),
                "last_done": last_done,
                "next_due": next_due,
                "status": event["status"],
            }
        )
    df = pd.DataFrame(rows)
    today_df = pd.DataFrame([{"today": today_iso, "label": f"Today ({_pretty(view['today'])})"}])

    _render_timeline_legend()

    x_scale = alt.Scale(domain=[start_iso, end_iso])
    color_scale = alt.Scale(
        domain=list(_MARKER_COLOURS),
        range=list(_MARKER_COLOURS.values()),
    )
    dot = alt.selection_point(name="dot", on="click", nearest=True, fields=["row_id"])

    points = (
        alt.Chart(df)
        .mark_circle(size=160, cursor="pointer")
        .encode(
            x=alt.X("date:T", scale=x_scale, title="Date"),
            y=alt.Y("item:N", title=None, sort=None),
            color=alt.Color("swatch:N", scale=color_scale, legend=None),
            detail="row_id:O",
            tooltip=[
                alt.Tooltip("item:N", title="Item"),
                alt.Tooltip("last_done:N", title="Last done"),
                alt.Tooltip("next_due:N", title="Next due"),
                alt.Tooltip("status:N", title="Status"),
            ],
        )
        .add_params(dot)
    )

    today_rule = (
        alt.Chart(today_df)
        .mark_rule(color="#111111", strokeDash=[5, 4], strokeWidth=2)
        .encode(x=alt.X("today:T", scale=x_scale))
    )

    chart = (points + today_rule).properties(
        height=max(180, 42 * df["item"].nunique() + 40)
    )
    picked = st.altair_chart(
        chart,
        width="stretch",
        on_select="rerun",
        key="year_chart",
    )
    _render_tapped_dot(picked, df)


def _timeline_dates(event: dict, jobs: list[dict], today: date) -> tuple[str, str]:
    """Pretty last-done and next-due dates for the job this dot belongs to."""
    for job in jobs:
        if str(job.get("item", "")) != event["item"]:
            continue
        done_raw = str(job.get("date_done") or "").strip()
        due_raw = str(job.get("due") or "").strip()
        done = parse_date(done_raw, today) if done_raw else None
        due = parse_date(due_raw, today) if due_raw else None
        is_done = event["event"] == "Last done" and done == event["date"]
        is_due = event["event"] == "Due" and due == event["date"]
        if is_done or is_due:
            last_done = _pretty(done) if done else "not recorded"
            next_due = _pretty(due) if due else "none"
            return last_done, next_due
    return "not recorded", "none"


def _render_timeline_legend() -> None:
    lines = (
        (_LAST_DONE, "●", "Black dot: when it was last done"),
        (_OVERDUE_OR_DUE, "●", "Red dot: overdue or due today"),
        (_DUE_SOON, "●", "Amber dot: due soon"),
        (_NOT_NEEDED, "●", "Grey dot: not needed yet"),
        ("#111111", "┆", "Dashed line: today"),
    )
    body = "".join(
        (
            '<div style="margin:0.15rem 0;line-height:1.45;">'
            f'<span style="color:{colour};font-weight:700;">{mark}</span> '
            f"{html.escape(words)}</div>"
        )
        for colour, mark, words in lines
    )
    st.markdown(
        f'<div class="uc-legend">{body}</div>',
        unsafe_allow_html=True,
    )
    st.caption("Tap a dot to see the dates.")


def _render_tapped_dot(picked, df: pd.DataFrame) -> None:
    points = []
    selection = getattr(picked, "selection", None)
    if selection is not None:
        points = selection.get("dot") or []
    if not points:
        return
    row_id = points[0].get("row_id")
    try:
        row_id = int(row_id)
    except (TypeError, ValueError):
        return
    match = df[df["row_id"] == row_id]
    if match.empty:
        return
    row = match.iloc[0]
    st.markdown(
        (
            f"<p><b>{_esc(row['item'])}</b><br>"
            f"Last done: {_esc(row['last_done'])}<br>"
            f"Next due: {_esc(row['next_due'])}<br>"
            f"{_esc(row['status'])}</p>"
        ),
        unsafe_allow_html=True,
    )


def _move_in_fields(today: date) -> None:
    checklist_nonce = st.session_state.setdefault("checklist_nonce", 0)
    st.write(
        "Tick the services your new home needs. Each one gets a suggested date "
        "in your service record. Nothing is booked."
    )
    move_in_date = st.date_input(
        "Move-in date",
        value=today,
        max_value=today,
        format="DD/MM/YYYY",
        key=f"move_in_date_{checklist_nonce}",
    )

    selected: list[str] = []
    for entry in MOVE_IN_ITEMS:
        due = suggested_due(move_in_date, entry["weeks"])
        weeks = entry["weeks"]
        when = "on the day you move in" if weeks == 0 else (
            "1 week after you move in" if weeks == 1 else f"{weeks} weeks after you move in"
        )
        checked = st.checkbox(
            f"{entry['item']} — {_pretty(due)} ({when})",
            value=False,
            key=f"move_in_chk_{checklist_nonce}_{entry['key']}",
        )
        st.caption(entry["reason"])
        if checked:
            selected.append(entry["key"])

    if st.button("Add ticked items to diary", key=f"move_in_save_{checklist_nonce}"):
        if not selected:
            st.warning("Tick at least one item to add it to your diary.")
        else:
            try:
                added = apply_checklist(st.session_state, selected, move_in_date, today)
                st.session_state["checklist_nonce"] = checklist_nonce + 1
                st.session_state["checklist_saved_msg"] = (
                    f"Added {len(added)} move-in {'item' if len(added) == 1 else 'items'} to your diary."
                )
                st.rerun()
            except JobValidationError as exc:
                st.error(str(exc))


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _pretty(day: date) -> str:
    """12 Oct 2026. Storage stays YYYY-MM-DD."""
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def _pretty_stored(value, today: date) -> str:
    parsed = parse_date(str(value or ""), today) if str(value or "").strip() else None
    return _pretty(parsed) if parsed else ""


def _reminder_label(key: str) -> str:
    labels = {
        "auto": "Usual timing",
        "3w": "Every 3 weeks",
        "4w": "Every 4 weeks",
        "6w": "Every 6 weeks",
        "8w": "Every 8 weeks",
        "3m": "Every 3 months",
        "6m": "Every 6 months",
        "12m": "Every 12 months",
        "off": "Don't remind me",
    }
    return labels.get(key, "Usual timing")


def _ago_phrase(done: date, today: date) -> str:
    days = (today - done).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 14:
        return f"{days} days ago"
    if days < 56:
        weeks = days // 7
        return f"{weeks} weeks ago"
    months = (today.year - done.year) * 12 + (today.month - done.month)
    if today.day < done.day:
        months -= 1
    if months <= 1:
        return "1 month ago"
    if months < 24:
        return f"{months} months ago"
    years = months // 12
    return "1 year ago" if years == 1 else f"{years} years ago"


def _job_sentence(job: dict, today: date) -> str:
    """One plain sentence from when it was done, the usual interval, and who did it."""
    cycle = _PLAIN_CYCLE.get(str(job.get("category") or ""), "This has no usual repeat")
    done_raw = str(job.get("date_done") or "").strip()
    done = parse_date(done_raw, today) if done_raw else None
    if done is not None:
        lead = f"Serviced {_ago_phrase(done, today)}"
    else:
        due = _pretty_stored(job.get("due"), today)
        lead = f"Not done yet, suggested for {due}" if due else "Not done yet"
    sentence = f"{lead}; {cycle}."
    name = str(job.get("professional_name") or "").strip()
    if name:
        sentence += f" {name} did it last time."
    return sentence


def _go_to(page: str) -> None:
    st.session_state["nav"] = page


def _load_example(day_iso: str) -> None:
    replace_with_example(st.session_state, date.fromisoformat(day_iso))
    st.session_state["from_example"] = True
    st.session_state["editing_index"] = None
    st.session_state["nav"] = "My service record"


def _clear_diary() -> None:
    st.session_state[JOBS_KEY] = []
    st.session_state["from_example"] = False
    st.session_state["editing_index"] = None
    st.session_state["nav"] = "My service record"


def _open_move_in() -> None:
    st.session_state["open_move_in"] = True
    st.session_state["nav"] = "My service record"


def _edit_at(index: int) -> None:
    st.session_state["editing_index"] = index
    st.session_state["nav"] = "Add a job"


def _fill_paste() -> None:
    st.session_state["paste_note"] = _PASTE_EXAMPLE


def _fill_problem(text: str) -> None:
    st.session_state["helper_problem"] = text


def _checked(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _config_value(name: str) -> str:
    """Secrets win when that key exists. A missing secrets file is ignored."""
    try:
        if name in st.secrets:
            secret = str(st.secrets[name]).strip()
            if secret:
                return secret
    except Exception:
        pass
    return os.environ.get(name, "").strip()


def _llm_settings() -> dict:
    key = _config_value("GROQ_API_KEY")
    model = _config_value("GROQ_MODEL")
    flag = _config_value("LLM_ENABLED")
    enabled = bool(key and model) and flag.lower() not in {"false", "0", "no", "off"}
    return {"api_key": key, "model": model, "enabled": enabled}


def _render_job_form(
    jobs: list[dict],
    today: date,
    *,
    preset: dict | None = None,
    preset_source: str | None = None,
    preset_nonce: int = 0,
    show_heading: bool = True,
) -> None:
    paste_mode = preset is not None
    if paste_mode:
        editing_index = None
        editing_job = preset
        key_prefix = f"paste_{preset_nonce}"
        heading = "Check this job before saving"
    else:
        editing_index = st.session_state.get("editing_index")
        if editing_index is not None and not (0 <= editing_index < len(jobs)):
            st.session_state["editing_index"] = None
            editing_index = None

        editing_job = jobs[editing_index] if editing_index is not None else None
        form_nonce = st.session_state.setdefault("form_nonce", 0)
        key_prefix = f"edit_{editing_index}" if editing_index is not None else f"add_{form_nonce}"
        heading = f"Edit job: {editing_job['item']}" if editing_job else "Add a job"

    if paste_mode:
        source_label = (
            "Read by AI" if preset_source == "ai" else "Read without AI (built-in rules)"
        )
        st.markdown(f"**{_esc(source_label)}**")
        try:
            preview_due = prepare_job(preset, today).get("due") or ""
            shown_due = _pretty_stored(preview_due, today) or "no reminder"
        except JobValidationError:
            shown_due = "not calculated until the date done is valid"
        st.caption(
            f"Next due date if you save: {shown_due}. Nothing is saved until you press Save."
        )
    if show_heading or paste_mode:
        st.subheader("Check this job before saving" if paste_mode else heading)

    default_item = editing_job["item"] if editing_job else ""
    default_cat = editing_job["category"] if editing_job else CATEGORIES[0]
    if default_cat not in CATEGORIES:
        default_cat = "other" if "other" in CATEGORIES else CATEGORIES[0]
    default_done = (
        parse_date(editing_job["date_done"], today)
        if editing_job and editing_job.get("date_done")
        else (None if editing_job else today)
    )
    default_done_by = editing_job.get("done_by", "") if editing_job else ""
    default_pro = editing_job.get("professional_name", "") if editing_job else ""
    default_warranty = (
        parse_date(editing_job["warranty_end"], today)
        if editing_job and editing_job.get("warranty_end")
        else None
    )
    default_reminder = editing_job.get("reminder", "auto") if editing_job else "auto"
    if default_reminder not in REMINDERS:
        default_reminder = "auto"
    default_notes = editing_job.get("notes", "") if editing_job else ""
    default_happy = _checked(editing_job.get("happily_again", False)) if editing_job else False

    with st.form(f"job_form_{key_prefix}"):
        col1, col2 = st.columns(2)
        with col1:
            item = st.text_input("What was serviced", value=default_item, placeholder="e.g. Living room AC")
            category = st.selectbox(
                "What kind of service",
                options=list(CATEGORIES),
                index=CATEGORIES.index(default_cat),
                format_func=lambda key: CATEGORY_LABELS[key],
            )
            date_done = st.date_input(
                "Date it was done",
                value=default_done,
                max_value=today,
                format="DD/MM/YYYY",
            )
            reminder = st.selectbox(
                "Remind me",
                options=list(REMINDERS),
                index=REMINDERS.index(default_reminder),
                format_func=_reminder_label,
            )
        with col2:
            done_by = st.text_input(
                "Company or service",
                value=default_done_by,
                placeholder="e.g. Urban Company",
            )
            professional_name = st.text_input(
                "Person's name",
                value=default_pro,
                placeholder="e.g. Ravi",
            )
            warranty_end = st.date_input(
                "Warranty ends",
                value=default_warranty,
                format="DD/MM/YYYY",
            )
        happily_again = st.checkbox(
            "I'd happily have this person back",
            value=default_happy,
        )

        notes = st.text_area(
            "Notes (optional)",
            value=default_notes,
            placeholder="What was done, which room, or anything useful to remember.",
        )

        if paste_mode or editing_job:
            save_col, cancel_col = st.columns(2)
            with save_col:
                submitted = st.form_submit_button("Save", width="stretch")
            with cancel_col:
                cancel_label = "Cancel" if paste_mode else "Cancel edit"
                cancelled = st.form_submit_button(cancel_label, width="stretch")
        else:
            submitted = st.form_submit_button("Save", width="stretch")
            cancelled = False

    if cancelled:
        if paste_mode:
            st.session_state["paste_draft"] = None
            st.session_state["paste_source"] = None
        else:
            st.session_state["editing_index"] = None
        st.rerun()

    if submitted:
        raw = {
            "item": item,
            "category": category,
            "date_done": date_done.isoformat() if date_done else "",
            "due": editing_job.get("due", "") if editing_job else "",
            "done_by": done_by,
            "professional_name": professional_name,
            "warranty_end": warranty_end.isoformat() if warranty_end else "",
            "reminder": reminder,
            "notes": notes,
            "happily_again": happily_again,
        }
        try:
            if paste_mode:
                add_job(st.session_state, raw, today)
                st.session_state["paste_draft"] = None
                st.session_state["paste_source"] = None
                saved_name = item.strip() or "Job"
            elif editing_index is not None:
                edit_job(st.session_state, editing_index, raw, today)
                st.session_state["editing_index"] = None
                saved_name = item.strip() or "Job"
            else:
                add_job(st.session_state, raw, today)
                st.session_state["form_nonce"] = form_nonce + 1
                saved_name = item.strip() or "Job"
            st.session_state["saved_banner"] = saved_name
            st.session_state["go_home"] = True
            st.rerun()
        except JobValidationError as exc:
            st.error(str(exc))

    if not paste_mode:
        with st.expander("How often these usually repeat", expanded=False):
            for key in CATEGORIES:
                st.markdown(f"- **{CATEGORY_LABELS[key]}**: {CATEGORY_WHY[key]}")


def _delete_at(index: int) -> None:
    delete_job(st.session_state, index)
    editing = st.session_state.get("editing_index")
    if editing == index:
        st.session_state["editing_index"] = None
    elif editing is not None and editing > index:
        st.session_state["editing_index"] = editing - 1


def _render_due_card(job: dict, today: date, index: int) -> None:
    job_status = status(job, today)
    with st.container(border=True):
        st.markdown(_status_badge_html(job_status), unsafe_allow_html=True)
        st.markdown(f"**{_esc(job['item'])}**")
        st.write(_job_sentence(job, today))
        edit_col, delete_col, _spacer = st.columns([1, 1, 4])
        with edit_col:
            st.button("Edit", key=f"edit_btn_{index}", on_click=_edit_at, args=(index,))
        with delete_col:
            st.button("Delete", key=f"delete_btn_{index}", on_click=_delete_at, args=(index,))


def _render_compact_row(job: dict, today: date, index: int) -> None:
    job_status = status(job, today)
    due = _pretty_stored(job.get("due"), today)
    due_text = due if due else "No next date"
    name_col, status_col, edit_col, delete_col = st.columns([3, 2, 1, 1])
    with name_col:
        st.markdown(f"**{_esc(job['item'])}**")
        st.caption(due_text)
    with status_col:
        st.markdown(_status_badge_html(job_status), unsafe_allow_html=True)
    with edit_col:
        st.button("Edit", key=f"edit_btn_{index}", on_click=_edit_at, args=(index,))
    with delete_col:
        st.button("Delete", key=f"delete_btn_{index}", on_click=_delete_at, args=(index,))


def _render_filled_home(jobs: list[dict], today: date) -> None:
    upcoming = coming_up(jobs, today)
    upcoming_ids = {id(job) for job in upcoming}
    indexed = list(enumerate(jobs))
    rest = [(index, job) for index, job in indexed if id(job) not in upcoming_ids]
    rest.sort(key=lambda pair: (pair[1].get("due") == "", pair[1].get("due") or "9999-99-99", pair[1]["item"].lower()))

    st.subheader("Coming up in the next 90 days")
    st.caption("Intervals are typical guidance, not manufacturer instructions.")
    if upcoming:
        by_id = {id(job): index for index, job in indexed}
        for job in upcoming:
            _render_due_card(job, today, by_id[id(job)])
    else:
        st.write("Nothing is due in the next 90 days.")

    if rest:
        st.subheader("Everything else")
        st.caption("Later, or with no reminder.")
        for index, job in rest:
            _render_compact_row(job, today, index)

    with st.expander("Your year at a glance"):
        _render_timeline(jobs, today)

    with st.expander("Just moved in?", expanded=bool(st.session_state.get("open_move_in"))):
        _move_in_fields(today)


def _service_to_look_for(route: str, text: str, job: dict | None) -> str:
    if route in {"off_topic", "wait"}:
        return "none yet"
    lowered = text.lower()
    if route == "self":
        if "rash" in lowered or "allerg" in lowered:
            return "Doctor"
        return "none yet"
    named = _service_from_text(lowered)
    if named:
        return named
    if job is not None:
        return _service_from_text(str(job.get("item") or "")) or CATEGORY_LABELS.get(
            job["category"], "none yet"
        )
    return "none yet"


def _service_from_text(lowered: str) -> str:
    for needle, name in (
        ("gas", "Gas safety"),
        ("cockroach", "Pest control"),
        ("termite", "Pest control"),
        ("pest", "Pest control"),
        ("mcb", "Electrician"),
        ("tripping", "Electrician"),
        ("power trip", "Electrician"),
        ("wiring", "Electrician"),
        ("spark", "Electrician"),
        ("shock", "Electrician"),
        ("fridge", "Fridge repair"),
        ("washing", "Washing machine repair"),
        ("purifier", "RO repair"),
        ("tastes odd", "RO repair"),
        ("geyser", "Geyser repair"),
        ("chimney", "Chimney repair"),
        ("air conditioner", "AC repair"),
        ("not cooling", "AC repair"),
        ("ac", "AC repair"),
        ("drain", "Plumber"),
        ("leak", "Plumber"),
        ("tap", "Plumber"),
        ("ceiling", "Plumber"),
        ("drip", "Plumber"),
    ):
        if needle in lowered:
            return name
    return ""


def _render_advice_card(card: dict) -> None:
    result = card["result"]
    route = result.get("route") or "off_topic"
    title = _CARD_TITLES.get(route, _CARD_TITLES["off_topic"])
    headline = result.get("message") if route == "off_topic" and result.get("message") else _CARD_HEADLINES.get(route, "")
    steps = []
    for step in (result.get("steps") or [])[:3]:
        text = str(step).strip()
        if text and text != _SAFETY_LINE:
            steps.append(text)
    source = (
        "Answered by AI" if result.get("source") == "ai" else "Answered by the built-in rules"
    )
    border = _OVERDUE_OR_DUE if route == "safety" else _LAST_DONE
    # Divs only. Streamlit lifts h3/p/ol out of a wrapper and drops its border.
    step_html = "".join(
        f'<div style="margin:0.2rem 0;">{index}. {_esc(step)}</div>'
        for index, step in enumerate(steps[:3], start=1)
    )
    trusted = str(result.get("trusted_pro") or "").strip()
    trusted_html = (
        f'<div style="margin:0.45rem 0;">You noted you\'d happily have '
        f"<b>{_esc(trusted)}</b> back.</div>"
        if trusted
        else ""
    )
    safety_html = (
        f'<div style="margin:0.45rem 0;font-weight:700;">{_esc(_SAFETY_LINE)}</div>'
        if route == "safety"
        else ""
    )
    st.markdown(
        (
            f'<div style="background:#FFFFFF;border:1px solid #E5E5E5;'
            f'border-left:3px solid {border};'
            f'border-radius:12px;padding:16px;margin:0.5rem 0;">'
            f'<div style="font-size:1.35rem;font-weight:700;margin-bottom:0.35rem;">{_esc(title)}</div>'
            f'<div style="margin-bottom:0.5rem;">{_esc(headline)}</div>'
            f"{step_html}"
            f"<div style=\"margin:0.45rem 0;\">Service to look for: {_esc(card.get('service') or 'none yet')}</div>"
            f"{trusted_html}"
            f"<div style=\"margin:0.45rem 0;\">{_esc(_WATCH_LINES.get(route, _WATCH_LINES['off_topic']))}</div>"
            f"{safety_html}"
            f'<div style="margin:0.45rem 0;">Nothing is booked from this diary.</div>'
            f'<div style="color:{_MUTED};margin-top:0.35rem;">{_esc(source)}</div>'
            f"</div>"
        ),
        unsafe_allow_html=True,
    )


def _render_paste_tab(today: date, llm: dict) -> None:
    st.subheader("Paste a booking message")
    st.caption(_PASTE_HINT)
    st.button("Try an example", on_click=_fill_paste, key="paste_example")

    with st.form("paste_read_form"):
        note = st.text_area(
            "Your note",
            placeholder="Paste your message here",
            height=140,
            key="paste_note",
        )
        read = st.form_submit_button("Read it", width="stretch")

    if read:
        if not str(note).strip():
            st.warning("Paste a note first. Nothing was saved.")
        else:
            result = extract_paste(
                str(note),
                today,
                api_key=llm["api_key"],
                model=llm["model"],
                enabled=llm["enabled"],
            )
            st.session_state["paste_nonce"] = st.session_state.get("paste_nonce", 0) + 1
            if result.get("draft"):
                st.session_state["paste_draft"] = result["draft"]
                st.session_state["paste_source"] = result.get("source")
                st.session_state["paste_miss"] = False
            else:
                st.session_state["paste_draft"] = None
                st.session_state["paste_source"] = None
                st.session_state["paste_miss"] = True
            st.rerun()

    if st.session_state.get("paste_miss") and not st.session_state.get("paste_draft"):
        st.info("That note is not a home job, so nothing was filled in. The diary is unchanged.")

    draft = st.session_state.get("paste_draft")
    if draft:
        _render_job_form(
            get_jobs(st.session_state),
            today,
            preset=draft,
            preset_source=st.session_state.get("paste_source"),
            preset_nonce=st.session_state.get("paste_nonce", 0),
        )


def _selected_helper_job(choice: str | None, jobs: list[dict]) -> tuple[list[dict], dict | None]:
    """None means the picker was left optional, so the whole diary is context."""
    if choice is None:
        return jobs, None
    if choice == "none":
        return [], None
    index = int(choice)
    if not 0 <= index < len(jobs):
        return jobs, None
    return [jobs[index]], jobs[index]


def _render_helper_tab(jobs: list[dict], today: date, llm: dict) -> None:
    st.subheader("Ask for help")
    st.caption("One honest answer. Nothing is booked, and the diary is not changed.")

    labels = {"none": "Not in my diary"}
    options = ["none"]
    for index, job in enumerate(jobs):
        key = str(index)
        options.append(key)
        labels[key] = job["item"]

    st.caption("Or start from one of these.")
    chip_cols = st.columns(3, gap="small")
    for index, sample in enumerate(_HELP_EXAMPLES):
        with chip_cols[index]:
            st.button(
                sample,
                key=f"help_example_{index}",
                on_click=_fill_problem,
                args=(sample,),
                wrap=True,
                width="stretch",
            )

    with st.form("helper_form"):
        choice = st.selectbox(
            "Which item?",
            options=options,
            index=None,
            placeholder="Optional",
            format_func=lambda key: labels.get(key, "Not in my diary"),
        )
        problem = st.text_area(
            "What's happening?",
            placeholder="For example: Bathroom tap drips slightly at night",
            height=120,
            key="helper_problem",
        )
        asked = st.form_submit_button("Ask the helper", width="stretch")

    if asked:
        if not str(problem).strip():
            st.warning("Describe what's happening.")
        else:
            context_jobs, picked = _selected_helper_job(choice, jobs)
            result = triage_problem(
                problem,
                context_jobs,
                today,
                api_key=llm["api_key"],
                model=llm["model"],
                enabled=llm["enabled"],
            )
            named = str(result.get("service") or "").strip()
            if not named or named == "a home service":
                named = _service_to_look_for(result.get("route") or "", problem, picked)
            st.session_state["helper_card"] = {
                "result": result,
                "service": named if named != "a home service" else "none yet",
            }
            st.rerun()

    card = st.session_state.get("helper_card")
    if card:
        _render_advice_card(card)


def _inject_layout() -> None:
    st.markdown(
        """
        <style>
        html, body, .stApp, [data-testid="stMarkdownContainer"] {
          font-size: 16px;
          color: #111111;
        }
        .block-container {
          padding-top: 2.75rem;
          padding-bottom: 1.5rem;
          max-width: 1040px;
        }
        h1, .uc-title {
          color: #111111 !important;
          font-weight: 700;
          font-size: 2rem;
          line-height: 1.2;
          margin-top: 0 !important;
          margin-bottom: 0.35rem;
        }
        [data-testid="stMarkdownContainer"] .uc-legend {
          color: #111111;
          font-size: 16px;
          line-height: 1.45;
          margin: 0 0 0.5rem;
          white-space: normal;
        }
        [data-testid="stMarkdownContainer"] p.uc-keep {
          color: #111111 !important;
          background: #F5F5F5;
          border: 1px solid #E5E5E5;
          border-radius: 12px;
          padding: 12px 16px;
          font-size: 16px;
          line-height: 1.45;
          margin: 0 0 1rem;
        }
        [data-testid="stMarkdownContainer"] p.uc-how {
          color: #9E9E9E !important;
          font-size: 13px !important;
          font-weight: 400;
          line-height: 1.45;
          margin: 0.35rem 0 1.25rem;
          padding: 0;
          background: none;
          border: none;
        }
        [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"] {
          background: #FFFFFF !important;
          border: 1px solid #E5E5E5 !important;
          border-radius: 12px !important;
          padding: 16px !important;
        }
        button[data-testid="stBaseButton-primary"],
        [data-testid="stFormSubmitButton"] button {
          background-color: #111111 !important;
          border: 1px solid #111111 !important;
          border-radius: 10px !important;
        }
        button[data-testid="stBaseButton-primary"],
        button[data-testid="stBaseButton-primary"] p,
        button[data-testid="stBaseButton-primary"] span,
        [data-testid="stFormSubmitButton"] button,
        [data-testid="stFormSubmitButton"] button p,
        [data-testid="stFormSubmitButton"] button span {
          color: #FFFFFF !important;
        }
        button[data-testid="stBaseButton-primary"]:hover,
        [data-testid="stFormSubmitButton"] button:hover {
          background-color: #333333 !important;
          border-color: #333333 !important;
        }
        button[data-testid="stBaseButton-primary"]:hover p,
        button[data-testid="stBaseButton-primary"]:hover span,
        [data-testid="stFormSubmitButton"] button:hover p,
        [data-testid="stFormSubmitButton"] button:hover span {
          color: #FFFFFF !important;
        }
        button[data-testid="stBaseButton-secondary"] {
          border-radius: 10px !important;
        }
        .st-key-try_example button,
        .st-key-add_first button,
        .st-key-moved_in button {
          min-height: 3.25rem;
          font-weight: 700;
        }
        [data-testid="stMarkdownContainer"] p.uc-footer {
          color: #9E9E9E !important;
          font-size: 12px !important;
          line-height: 1.4;
          margin-top: 2.75rem;
          padding-top: 1rem;
        }
        @media (max-width: 700px) {
          .block-container { padding-left: 0.75rem; padding-right: 0.75rem; }
          h1, .uc-title { font-size: 1.6rem; }
          [data-testid="stHorizontalBlock"] { flex-direction: column; }
          [data-testid="stHorizontalBlock"] > div {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 0 !important;
          }
          [data-testid="stHorizontalBlock"]:has(.st-key-help_example_0) {
            flex-direction: row !important;
            gap: 8px;
          }
          [data-testid="stHorizontalBlock"]:has(.st-key-help_example_0) > div {
            width: auto !important;
            flex: 1 1 0 !important;
            min-width: 0 !important;
          }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_save_popover(jobs: list[dict], today: date) -> None:
    with st.popover("Save / load", icon=":material/download:"):
        st.download_button(
            "Save my diary",
            data=export_diary(jobs),
            file_name="home-diary.json",
            mime="application/json",
        )
        uploaded = st.file_uploader("Load a saved diary", type=["json"])
        if uploaded is not None:
            token = getattr(uploaded, "file_id", None) or f"{uploaded.name}:{uploaded.size}"
            if st.session_state.get("upload_token") != token:
                st.session_state["upload_token"] = token
                try:
                    restored = import_diary(uploaded.getvalue().decode("utf-8"), today)
                except UnicodeDecodeError:
                    st.session_state["upload_error"] = "This file is not a diary."
                except DiaryImportError as exc:
                    st.session_state["upload_error"] = str(exc)
                    st.session_state["upload_ok"] = None
                else:
                    st.session_state[JOBS_KEY] = restored
                    st.session_state["from_example"] = False
                    st.session_state["editing_index"] = None
                    st.session_state["upload_error"] = None
                    st.session_state["upload_ok"] = (
                        f"Loaded {len(restored)} {'job' if len(restored) == 1 else 'jobs'}."
                    )
                    st.rerun()
        upload_error = st.session_state.get("upload_error")
        if upload_error:
            st.error(upload_error)
        elif st.session_state.get("upload_ok"):
            st.success(st.session_state["upload_ok"])
        st.caption("Your diary lives only in this browser session.")


def _render_info_popover(llm: dict) -> None:
    with st.popover("About", icon=":material/info:"):
        if llm["enabled"]:
            st.markdown("**AI: on**")
        else:
            st.markdown("**AI: off (using built-in rules)**")
        st.write("Your diary stays in this browser session. Use Save / load to keep it.")
        st.caption("Concept prototype for a product case study. Not affiliated with Urban Company.")


def _render_empty_home(today: date) -> None:
    st.subheader("Your home's service record is empty")
    st.write(
        "It will list each service (AC, cleaning, pest control, salon…), "
        "when it was done, and when it's next due."
    )
    left, middle, right = st.columns(3)
    with left:
        st.button(
            "Try an example home",
            key="try_example",
            type="primary",
            width="stretch",
            on_click=_load_example,
            args=(today.isoformat(),),
        )
        st.caption("A finished home, so you can see what due dates look like.")
    with middle:
        st.button(
            "Add my first job",
            key="add_first",
            width="stretch",
            on_click=_go_to,
            args=("Add a job",),
        )
        st.caption("Type a service you already had, or paste a booking message.")
    with right:
        st.button(
            "Just moved in?",
            key="moved_in",
            width="stretch",
            on_click=_open_move_in,
        )
        st.caption("Tick what a new home needs. Nothing is booked.")
    if st.session_state.get("open_move_in"):
        _move_in_fields(today)


def _render_example_banner() -> None:
    if not st.session_state.get("from_example"):
        return
    st.info("You're looking at an example home.")
    st.button("Clear it and start my own", on_click=_clear_diary, key="clear_example")


def _render_add_tab(jobs: list[dict], today: date, llm: dict) -> None:
    left, right = st.columns(2)
    with left:
        st.subheader("Type it in")
        st.caption("Name the service, the day it was done, and who did it.")
        editing = st.session_state.get("editing_index") is not None
        _render_job_form(jobs, today, show_heading=editing)
    with right:
        _render_paste_tab(today, llm)


def main() -> None:
    st.set_page_config(
        page_title="UC Home Diary",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    llm = _llm_settings()
    if st.session_state.pop("go_home", False):
        st.session_state["nav"] = "My service record"
    _inject_layout()

    st.markdown('<h1 class="uc-title">UC Home Diary</h1>', unsafe_allow_html=True)
    st.caption("A simple diary for what was done in your home and when it's next due.")
    st.write(
        "Most people forget when the AC was last serviced or who fixed the tap. "
        "Note each home service here once, and the app tells you what's due next "
        "and who you'd call back. It never books anything or shows offers."
    )
    st.markdown(
        '<p class="uc-how">How it works: 1 Add what was serviced → 2 See what\'s due next → 3 Ask when something breaks</p>',
        unsafe_allow_html=True,
    )
    _render_example_banner()

    if not st.session_state.get("nav"):
        st.session_state["nav"] = "My service record"
    jobs = get_jobs(st.session_state)
    nav_col, save_col, info_col = st.columns([6, 1.35, 0.45], vertical_alignment="center")
    with nav_col:
        page = (
            st.segmented_control(
                "Section",
                ["My service record", "Add a job", "Ask for help"],
                selection_mode="single",
                label_visibility="collapsed",
                key="nav",
                width="stretch",
            )
            or "My service record"
        )
    with save_col:
        _render_save_popover(jobs, today)
    with info_col:
        _render_info_popover(llm)

    if page == "My service record":
        if jobs:
            st.markdown(
                '<p class="uc-keep">Your diary isn\'t saved online. Refreshing clears it. '
                "Use Save / load → Download to keep it.</p>",
                unsafe_allow_html=True,
            )
        saved_name = st.session_state.pop("saved_banner", None)
        if saved_name:
            st.markdown(
                f"<p>Saved <strong>{_esc(saved_name)}</strong> to your diary.</p>",
                unsafe_allow_html=True,
            )
        checklist_msg = st.session_state.pop("checklist_saved_msg", None)
        if checklist_msg:
            st.success(checklist_msg)
        if jobs:
            _render_filled_home(jobs, today)
        else:
            _render_empty_home(today)
    elif page == "Add a job":
        _render_add_tab(jobs, today, llm)
    else:
        _render_helper_tab(jobs, today, llm)

    st.markdown(
        '<p class="uc-footer">Concept prototype for a product case study. Not affiliated with Urban Company.</p>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
