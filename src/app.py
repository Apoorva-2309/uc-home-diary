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
    REMINDER_LABELS,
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
_LAST_DONE = "#0E5E63"
_OVERDUE_OR_DUE = "#E8553F"
_DUE_SOON = "#B7791F"
_NOT_NEEDED = "#5A6577"
_MUTED = "#6B7280"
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
    "pro": "Needs a professional. Nothing is booked from this diary.",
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
_LEGEND = (
    (_LAST_DONE, "Last done", "The date the job was completed."),
    (_OVERDUE_OR_DUE, "Overdue or due", "Next date is today or already past."),
    (_DUE_SOON, "Due soon", "Next date is inside the soon window (due in a few days)."),
    (_NOT_NEEDED, "Not needed yet", "A later next date. Too early to treat it as due."),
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
        dot, bg, fg = _OVERDUE_OR_DUE, "#FDECE9", "#9B2C1D"
    elif status_label.startswith("Due in") or status_label.startswith("Suggested in"):
        dot, bg, fg = _DUE_SOON, "#FDF5E6", "#8A5A10"
    elif status_label == "Not needed yet":
        dot, bg, fg = _NOT_NEEDED, "#EEF1F5", "#384252"
    else:
        dot, bg, fg = _MUTED, "#F3F4F6", "#4B5563"

    safe = html.escape(status_label)
    return (
        f'<span style="display:inline-flex;align-items:center;gap:0.35rem;'
        f'padding:0.2rem 0.6rem;border-radius:999px;background:{bg};color:{fg};'
        f'font-size:0.85rem;font-weight:600;border:1px solid {dot}40;">'
        f'<span style="color:{dot};font-size:0.75rem;">●</span>{safe}</span>'
    )


def _render_timeline(jobs: list[dict], today: date) -> None:
    st.subheader("Timeline (6 months back to 6 months ahead)")
    if not jobs:
        st.info("Add a job below or click **Load an example home** to see your timeline.")
        return

    view = timeline(jobs, today)
    start_iso = view["window_start"].isoformat()
    end_iso = view["window_end"].isoformat()
    today_iso = view["today"].isoformat()

    events = view["events"]
    if not events:
        st.info("None of your saved dates fall within the 6-month window around today.")
        return

    df = pd.DataFrame(
        [
            {
                "item": e["item"],
                "kind": "Last done" if e["event"] == "Last done" else "Next due",
                "swatch": "Last done" if e["event"] == "Last done" else _due_swatch(e["status"]),
                "date": e["date"].isoformat(),
                "date_label": e["date"].isoformat(),
                "status": e["status"],
            }
            for e in events
        ]
    )
    today_df = pd.DataFrame([{"today": today_iso, "label": f"Today ({today_iso})"}])

    x_scale = alt.Scale(domain=[start_iso, end_iso])
    color_scale = alt.Scale(
        domain=list(_MARKER_COLOURS),
        range=list(_MARKER_COLOURS.values()),
    )

    points = (
        alt.Chart(df)
        .mark_circle(size=120)
        .encode(
            x=alt.X("date:T", scale=x_scale, title="Date"),
            y=alt.Y("item:N", title="Item", sort=None),
            color=alt.Color("swatch:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("item:N", title="Item"),
                alt.Tooltip("kind:N", title="Marker"),
                alt.Tooltip("date_label:N", title="Date"),
                alt.Tooltip("status:N", title="Status"),
            ],
        )
    )

    today_rule = (
        alt.Chart(today_df)
        .mark_rule(color="#1565C0", strokeDash=[5, 4], strokeWidth=2)
        .encode(
            x=alt.X("today:T", scale=x_scale),
            tooltip=[alt.Tooltip("label:N", title="Reference")],
        )
    )

    today_label = (
        alt.Chart(today_df)
        .mark_text(align="left", dx=5, dy=-8, color="#1565C0", fontWeight="bold")
        .encode(
            x=alt.X("today:T", scale=x_scale),
            text="label:N",
        )
    )

    chart = (points + today_rule + today_label).properties(
        height=max(180, 42 * df["item"].nunique() + 60)
    )
    st.altair_chart(chart, width="stretch")
    legend_rows = "".join(
        (
            f'<div style="margin:0.15rem 0;">'
            f'<span style="color:{colour};font-weight:700;">●</span> '
            f"<b>{name}</b> — {meaning}</div>"
        )
        for colour, name, meaning in _LEGEND
    )
    st.markdown(legend_rows, unsafe_allow_html=True)


def _render_move_in_checklist(today: date) -> None:
    checklist_nonce = st.session_state.setdefault("checklist_nonce", 0)
    with st.expander("Just moved in?"):
        st.write("Tick only what yours needs. Nothing is booked.")
        move_in_date = st.date_input(
            "Move-in date",
            value=today,
            max_value=today,
            key=f"move_in_date_{checklist_nonce}",
        )

        selected: list[str] = []
        for entry in MOVE_IN_ITEMS:
            due = suggested_due(move_in_date, entry["weeks"])
            weeks = entry["weeks"]
            offset_label = "move-in day" if weeks == 0 else (f"+{weeks} week" if weeks == 1 else f"+{weeks} weeks")
            checked = st.checkbox(
                f"**{entry['item']}** ({CATEGORY_LABELS[entry['category']]}) — suggested {due.isoformat()} ({offset_label})",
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

    saved_msg = st.session_state.pop("checklist_saved_msg", None)
    if saved_msg:
        st.success(saved_msg)


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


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
            preview_due = prepare_job(preset, today).get("due") or "no reminder"
        except JobValidationError:
            preview_due = "not calculated until date done is valid"
        st.caption(
            f"Due date stored on save: {preview_due}. Nothing is saved until you press Save."
        )
    st.subheader(heading)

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
            item = st.text_input("Item *", value=default_item, placeholder="e.g. Living room AC")
            category = st.selectbox(
                "Category *",
                options=list(CATEGORIES),
                index=CATEGORIES.index(default_cat),
                format_func=lambda key: f"{CATEGORY_LABELS[key]} ({key})",
            )
            date_done = st.date_input(
                "Date done *",
                value=default_done,
                max_value=today,
            )
            reminder = st.selectbox(
                "Reminder",
                options=list(REMINDERS),
                index=REMINDERS.index(default_reminder),
                format_func=lambda key: REMINDER_LABELS[key],
            )
        with col2:
            done_by = st.text_input(
                "Done by (optional)",
                value=default_done_by,
                placeholder="e.g. Urban Company or local pro",
            )
            professional_name = st.text_input(
                "Professional's name (optional)",
                value=default_pro,
                placeholder="e.g. Ravi",
            )
            warranty_end = st.date_input(
                "Warranty end (optional)",
                value=default_warranty,
            )
            happily_again = st.checkbox(
                "I'd happily have this pro back",
                value=default_happy,
            )

        notes = st.text_area(
            "Notes (optional)",
            value=default_notes,
            placeholder="What was done, which room, or anything useful to remember.",
        )

        btn_col1, btn_col2 = st.columns([1, 3])
        with btn_col1:
            if paste_mode:
                save_label = "Save"
            elif editing_job:
                save_label = "Save changes"
            else:
                save_label = "Add job"
            submitted = st.form_submit_button(save_label)
        with btn_col2:
            if paste_mode:
                cancelled = st.form_submit_button("Cancel")
            elif editing_job:
                cancelled = st.form_submit_button("Cancel edit")
            else:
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
                st.session_state["paste_saved_msg"] = item.strip() or "Job"
            elif editing_index is not None:
                edit_job(st.session_state, editing_index, raw, today)
                st.session_state["editing_index"] = None
            else:
                add_job(st.session_state, raw, today)
                st.session_state["form_nonce"] = form_nonce + 1
            st.rerun()
        except JobValidationError as exc:
            st.error(str(exc))

    with st.expander("Typical intervals and why"):
        for key in CATEGORIES:
            st.markdown(f"- **{CATEGORY_LABELS[key]}** (`{key}`): {CATEGORY_WHY[key]}")


def _render_job_list(jobs: list[dict], today: date) -> None:
    st.subheader(f"Home record ({len(jobs)})")
    if not jobs:
        st.info("No jobs yet. Add one below or click **Load an example home** above.")
        return

    for idx, job in enumerate(jobs):
        job_status = status(job, today)
        cat_key = job["category"]
        cat_label = CATEGORY_LABELS.get(cat_key, cat_key)

        with st.container(border=True):
            top_left, top_right = st.columns([3, 1])
            with top_left:
                title = f"**{job['item']}** · {cat_label} (`{cat_key}`)"
                if job.get("happily_again"):
                    title += " · Trusted pro"
                st.markdown(title)
            with top_right:
                st.markdown(_status_badge_html(job_status), unsafe_allow_html=True)

            details = [
                f"Done: {job['date_done'] or '—'}",
                f"Due: {job['due'] or '—'}",
                f"Reminder: {REMINDER_LABELS.get(job['reminder'], job['reminder'])}",
            ]
            if job.get("done_by"):
                details.append(f"By: {job['done_by']}")
            if job.get("professional_name"):
                details.append(f"Pro: {job['professional_name']}")
            if job.get("warranty_end"):
                details.append(f"Warranty until: {job['warranty_end']}")
            st.caption(" | ".join(details))

            if job.get("notes"):
                st.write(job["notes"])

            action_edit, action_delete, _ = st.columns([1, 1, 6])
            with action_edit:
                if st.button("Edit", key=f"edit_btn_{idx}"):
                    st.session_state["editing_index"] = idx
                    st.rerun()
            with action_delete:
                if st.button("Delete", key=f"delete_btn_{idx}"):
                    delete_job(st.session_state, idx)
                    if st.session_state.get("editing_index") == idx:
                        st.session_state["editing_index"] = None
                    elif (
                        st.session_state.get("editing_index") is not None
                        and st.session_state["editing_index"] > idx
                    ):
                        st.session_state["editing_index"] -= 1
                    st.rerun()


def _render_due_card(job: dict, today: date) -> None:
    job_status = status(job, today)
    cat_key = job["category"]
    cat_label = CATEGORY_LABELS.get(cat_key, cat_key)
    why = CATEGORY_WHY.get(cat_key, "")

    with st.container(border=True):
        top_left, top_right = st.columns([3, 1])
        with top_left:
            title = f"**{job['item']}** · {cat_label} (`{cat_key}`)"
            if job.get("happily_again") and job.get("professional_name"):
                title += f" · Trusted pro: {job['professional_name']}"
            elif job.get("happily_again"):
                title += " · Trusted pro"
            st.markdown(title)
        with top_right:
            st.markdown(_status_badge_html(job_status), unsafe_allow_html=True)

        details = [
            f"Last done: {job['date_done'] or '—'}",
            f"Due: {job['due'] or '—'}",
            f"Reminder: {REMINDER_LABELS.get(job['reminder'], job['reminder'])}",
        ]
        if job.get("warranty_end"):
            details.append(f"Warranty until: {job['warranty_end']}")
        st.caption(" | ".join(details))
        if why:
            st.write(why)


def _render_whats_due_tab(jobs: list[dict], today: date) -> None:
    st.subheader("What's due next")
    st.caption("Intervals are typical guidance, not manufacturer instructions.")

    if not jobs:
        st.info("No jobs yet. Add one on the **Home** tab or click **Load an example home** above.")
        return

    upcoming = coming_up(jobs, today)
    n_services = len(upcoming)
    n_types = len({job["category"] for job in upcoming})
    svc_word = "service" if n_services == 1 else "services"
    type_word = "type" if n_types == 1 else "types"

    if upcoming:
        summary_items = ", ".join(
            f"{job['item']} ({status(job, today)})" for job in upcoming
        )
        box_text = (
            f"**Coming up in the next 90 days:** {n_services} {svc_word} "
            f"across {n_types} {type_word}: {summary_items}"
        )
        st.info(box_text)
    else:
        st.info("Coming up in the next 90 days: 0 services across 0 types.")

    st.markdown("#### Coming up in the next 90 days")
    if upcoming:
        for job in upcoming:
            _render_due_card(job, today)
    else:
        st.write("Nothing is overdue or due in the next 90 days.")

    upcoming_ids = {id(job) for job in upcoming}
    rest = [job for job in jobs if id(job) not in upcoming_ids]
    rest.sort(key=lambda j: (j.get("due") == "", j.get("due") or "9999-99-99", j["item"].lower()))

    if rest:
        st.markdown("#### Later or no reminder")
        for job in rest:
            _render_due_card(job, today)


def _service_to_look_for(route: str, text: str, job: dict | None) -> str:
    if route in {"off_topic", "wait", "self"}:
        return "none yet"
    if job is not None:
        return CATEGORY_LABELS.get(job["category"], str(job.get("category") or "a home service"))
    lowered = f" {text.lower()} "
    for needle, name in (
        ("gas", "Gas safety"),
        ("spark", "Electrical"),
        ("shock", "Electrical"),
        ("socket", "Electrical"),
        ("switch", "Electrical"),
        ("smoke", "A safety check"),
        ("burning", "A safety check"),
        ("not cooling", "AC service"),
        ("air conditioner", "AC service"),
        (" ac ", "AC service"),
        ("geyser", "Geyser service"),
        ("pest", "Pest control"),
        ("tap", "Plumbing"),
        ("drip", "Plumbing"),
        ("leak", "Plumbing"),
    ):
        if needle in lowered:
            return name
    return "a home service"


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
            f'<div style="border:1px solid #E6E8EC;border-left:6px solid {border};'
            f'border-radius:12px;padding:0.9rem 1rem;margin:0.5rem 0;">'
            f'<div style="font-size:1.35rem;font-weight:700;margin-bottom:0.35rem;">{_esc(title)}</div>'
            f'<div style="margin-bottom:0.5rem;">{_esc(headline)}</div>'
            f"{step_html}"
            f"<div style=\"margin:0.45rem 0;\">Service to look for: {_esc(card.get('service') or 'none yet')}</div>"
            f"{trusted_html}"
            f"<div style=\"margin:0.45rem 0;\">{_esc(_WATCH_LINES.get(route, _WATCH_LINES['off_topic']))}</div>"
            f"{safety_html}"
            f'<div style="color:{_MUTED};margin-top:0.35rem;">{_esc(source)}</div>'
            f"</div>"
        ),
        unsafe_allow_html=True,
    )


def _render_paste_tab(today: date, llm: dict) -> None:
    st.subheader("Paste a job")
    st.caption(_PASTE_HINT)
    saved_name = st.session_state.pop("paste_saved_msg", None)
    if saved_name:
        st.markdown(
            f"<p>Saved <strong>{_esc(saved_name)}</strong> to your diary.</p>",
            unsafe_allow_html=True,
        )

    with st.form("paste_read_form"):
        note = st.text_area(
            "Your note",
            placeholder=_PASTE_HINT,
            height=140,
        )
        read = st.form_submit_button("Read it")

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
    st.subheader("Something's wrong?")
    st.caption("One honest answer. Nothing is booked, and the diary is not changed.")

    labels = {"none": "Not in my diary"}
    options = ["none"]
    for index, job in enumerate(jobs):
        key = str(index)
        options.append(key)
        labels[key] = f"{job['item']} ({CATEGORY_LABELS.get(job['category'], job['category'])})"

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
        )
        asked = st.form_submit_button("Ask the helper")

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
            st.session_state["helper_card"] = {
                "result": result,
                "service": _service_to_look_for(result.get("route") or "", problem, picked),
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
        }
        .block-container { padding-top: 1.25rem; }
        .uc-header {
          background: #0E5E63;
          color: #FFFFFF;
          border-radius: 12px;
          padding: 28px 26px 22px;
          margin-bottom: 0.85rem;
          overflow: visible;
        }
        .uc-header h1 {
          font-size: 1.8rem;
          font-weight: 700;
          line-height: 1.2;
          margin-top: 0;
          margin-bottom: 0.35rem;
          color: #FFFFFF;
        }
        .uc-header .uc-line { margin: 0; line-height: 1.4; }
        @media (max-width: 700px) {
          .block-container { padding-left: 0.75rem; padding-right: 0.75rem; }
          .uc-header { padding: 28px 18px 22px; }
          .uc-header h1 { font-size: 1.45rem; }
          [data-testid="stHorizontalBlock"] { flex-direction: column; }
          [data-testid="stHorizontalBlock"] > div {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 0 !important;
          }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_sidebar(jobs: list[dict], today: date, llm: dict) -> None:
    with st.sidebar:
        if llm["enabled"]:
            st.markdown("**AI: on**")
        else:
            st.markdown("**AI: off (using built-in rules)**")
        st.markdown("**How it works**")
        st.markdown(
            "Record jobs or paste a booking summary.\n\n"
            "See what's due in the next 90 days.\n\n"
            "Get honest advice when something breaks.\n\n"
            "Nothing is booked or sent anywhere."
        )
        st.download_button(
            "Download my diary",
            data=export_diary(jobs),
            file_name="home-diary.json",
            mime="application/json",
        )
        uploaded = st.file_uploader("Upload a diary", type=["json"])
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
        st.caption("Your diary lives only in this browser session. Download it to keep it.")


def main() -> None:
    st.set_page_config(page_title="UC Home Diary", layout="wide")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    llm = _llm_settings()
    _inject_layout()

    st.markdown(
        """
        <div class="uc-header">
          <h1>UC Home Diary</h1>
          <p class="uc-line">Free. No offers, discounts or memberships. It never books or messages anyone.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("A simple memory for what was done in your home, when it is next due, and who you trusted.")
    if st.button("Load an example home", type="primary"):
        replace_with_example(st.session_state, today)
        st.session_state["editing_index"] = None
        st.rerun()

    jobs = get_jobs(st.session_state)
    _render_sidebar(jobs, today, llm)

    home_tab, due_tab, paste_tab, helper_tab = st.tabs(
        ["Home", "What's due next", "Paste a job", "Something's wrong?"]
    )

    with home_tab:
        _render_timeline(jobs, today)
        st.divider()
        _render_move_in_checklist(today)
        st.divider()
        _render_job_list(jobs, today)
        st.divider()
        _render_job_form(jobs, today)

    with due_tab:
        _render_whats_due_tab(jobs, today)

    with paste_tab:
        _render_paste_tab(today, llm)

    with helper_tab:
        _render_helper_tab(jobs, today, llm)


if __name__ == "__main__":
    main()
