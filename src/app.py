"""UC Home Diary — Streamlit UI (composition root)."""

from __future__ import annotations

from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from diary.due import (
    CATEGORY_LABELS,
    CATEGORY_WHY,
    REMINDER_LABELS,
    status,
    timeline,
)
from diary.model import CATEGORIES, REMINDERS, JobValidationError, parse_date
from diary.state import add_job, delete_job, edit_job, get_jobs, replace_with_example

# Last done is always teal. Next due follows the job status.
_LAST_DONE = "#0E5E63"
_OVERDUE_OR_DUE = "#E8553F"
_DUE_SOON = "#B7791F"
_NOT_NEEDED = "#5A6577"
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


def _render_job_form(jobs: list[dict], today: date) -> None:
    editing_index = st.session_state.get("editing_index")
    if editing_index is not None and not (0 <= editing_index < len(jobs)):
        st.session_state["editing_index"] = None
        editing_index = None

    editing_job = jobs[editing_index] if editing_index is not None else None
    form_nonce = st.session_state.setdefault("form_nonce", 0)
    key_prefix = f"edit_{editing_index}" if editing_index is not None else f"add_{form_nonce}"

    heading = f"Edit job: {editing_job['item']}" if editing_job else "Add a job"
    st.subheader(heading)

    default_item = editing_job["item"] if editing_job else ""
    default_cat = editing_job["category"] if editing_job else CATEGORIES[0]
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
    default_notes = editing_job.get("notes", "") if editing_job else ""
    default_happy = bool(editing_job.get("happily_again", False)) if editing_job else False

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
            submitted = st.form_submit_button("Save changes" if editing_job else "Add job")
        with btn_col2:
            cancelled = st.form_submit_button("Cancel edit") if editing_job else False

    if cancelled:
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
            if editing_index is not None:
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
                st.markdown(f"**{job_status}**")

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


def main() -> None:
    st.set_page_config(page_title="UC Home Diary", layout="wide")
    today = date.today()

    header_left, header_right = st.columns([3, 1])
    with header_left:
        st.title("UC Home Diary")
        st.caption("A simple memory for what was done in your home, when it is next due, and who you trusted.")
    with header_right:
        st.write("")
        if st.button("Load an example home", type="primary"):
            replace_with_example(st.session_state, today)
            st.session_state["editing_index"] = None
            st.rerun()

    jobs = get_jobs(st.session_state)

    _render_timeline(jobs, today)
    st.divider()
    _render_job_list(jobs, today)
    st.divider()
    _render_job_form(jobs, today)


if __name__ == "__main__":
    main()
