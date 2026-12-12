# UC Home Diary — Architecture (MVP)

**Product:** UC Home Diary
**Status:** Ready to build
**Date:** 12 December 2026
**Source:** [PRD.md](PRD.md)

The app is a single Streamlit process. The diary lives in the browser session. Groq is called only for paste extraction and problem triage, and only after the user submits text. If Groq is off or fails, the same screens run on built-in rules. Nothing books, messages, scrapes, prices, or stores an address, phone number, invoice, or personal document.

Pasted text and helper text are untrusted data. They are not instructions to the app.

---

## 1. Components

```
+--------------------------- src/app.py ----------------------------+
| Streamlit UI                                                      |
| record | 90-day view | timeline | paste | helper | checklist      |
| reads st.secrets, passes key + model in, sidebar "AI: on/off"     |
+--------+---------------------------+-----------------+------------+
         | writes / reads            | paste as data   | problem text
         v                           v                 v
+-------------------+      +------------------+      |
| Diary state       |      | Groq LLM client  |      |
| session jobs      |      | no Streamlit     |      |
+---------+---------+      +--------+---------+      |
          |                         | fail / off      |
          |                         v                 |
          |                +------------------+       |
          |                | Rule fallbacks   |<------+
          |                | extract | triage |
          |                +------------------+
          v
+-------------------+      +----------------------+
| Due-date engine   |      | JSON import / export |
| status, 90 days,  |      | session <-> file     |
| +/- 6 month chart |      +----------------------+
+-------------------+
```

| Component | Responsibility | Depends on |
| --- | --- | --- |
| **Streamlit UI** (`src/app.py`) | Renders every screen, holds widget state, and calls the other components. The only module that reads `st.secrets`. Passes the Groq key and model into the client. Shows **AI: on** or **AI: off** in the sidebar. Shows a confirm form before a pasted job is saved. Shows one helper route and at most three steps, plus **Answered by AI** or **Answered by the built-in rules**. Has no booking, message, price, or personal-data fields. | Diary state, due-date engine, Groq client, JSON import/export |
| **Diary state** (`src/diary/`) | The list of jobs for this session: add, edit, delete, load example home, load move-in ticks. | Nothing outside `src/diary/` |
| **Due-date engine** (`src/diary/`) | Pure functions. Writes `due` when a job is saved. On read, computes status, the 90-day list, and timeline markers. Uses the category table and the reminder override. | Job records |
| **Groq LLM client** (`src/ai/`) | Two calls: extract a job from pasted text, and triage a problem given diary context. Accepts the API key and model name as arguments. If either argument is omitted, reads that name from the environment. Never imports Streamlit. Returns the same shapes the rules return, plus a source flag. On an empty key, an empty model, `LLM_ENABLED=false`, a timeout, or a bad response, it returns no result so the caller uses rules. | Groq free tier |
| **Rule-based fallbacks** (`src/rules/`) | The same two operations without a network call. Keyword and date parsing for paste, treating the text as data. A fixed route table for triage, including safety phrases and the mentor sentences. | No network, no Streamlit |
| **JSON import and export** (`src/diary/`) | Turns the session diary into a JSON file and replaces the session from an uploaded file after schema checks. Restores the stored `due`. Does not recalculate it. | Diary state |

The UI is the only place that knows about Streamlit. Diary, due dates, rules, and the Groq client are plain Python so tests can call them without a browser.

**Secrets.** `app.py` resolves `GROQ_API_KEY` and `GROQ_MODEL` from `st.secrets` when the key is present there, otherwise from the process environment. It passes those strings into the client. `.env` and `.streamlit/secrets.toml` are gitignored. The model id is never hard-coded.

**LLM switch.** The client is called only when the resolved key and model are non-empty and `LLM_ENABLED` is not `false`. The sidebar shows **AI: on** in that case and **AI: off** otherwise. A Groq error takes the rules path. The page stays up. Every paste card and helper card says **Answered by AI** or **Answered by the built-in rules**, matching the source that produced it.

**What is stored, and what is derived.** A job stores item, category key, date done, `due` (`YYYY-MM-DD` or empty), done by, professional's name, warranty end, reminder, notes, and "I'd happily have this pro back". Status text and timeline markers are computed on each read. Saving a normal job writes `due` from date done plus the active interval. Saving a move-in item writes `due` from the move-in date plus that item's weeks, and leaves date done empty.

### Job fields

| Field | Rule |
| --- | --- |
| item | Required text. |
| category | Required. One of the keys below. |
| date done | Required for a normal job. Empty for a move-in item. `YYYY-MM-DD`. Never a future date. A day and month with no year use the latest occurrence that is not after today. |
| due | `YYYY-MM-DD` or empty. Set on save. Not typed as a substitute for date done. |
| done by | Optional. Urban Company or another provider. |
| professional's name | Optional. |
| warranty end | Optional `YYYY-MM-DD`. |
| reminder | `auto`, `3w`, `4w`, `6w`, `8w`, `3m`, `6m`, `12m`, or `off`. Default `auto`. |
| notes | Optional. |
| I'd happily have this pro back | Yes or no. |

### Categories and intervals

Week intervals are 7 days times the number of weeks. Month intervals are calendar months (12 Oct plus 6 months is 12 Apr). A month-end that does not exist clamps to the last day of the target month.

| Key | Interval | Why |
| --- | --- | --- |
| `ac` | 6 months | AC servicing is typically twice a year so cooling holds through the hot months. |
| `ro` | 6 months | RO filters are typically changed about every six months. |
| `wm` | 6 months | A washing-machine service twice a year clears lint and checks the drum. |
| `fridge` | 12 months | A fridge is usually serviced about once a year unless it is failing. |
| `geyser` | 12 months | Geyser descaling is typically yearly so heating stays safe. |
| `chimney` | 6 months | A kitchen chimney collects grease and is typically cleaned about twice a year. |
| `tank` | 6 months | Overhead and underground water tanks are typically cleaned about twice a year. |
| `pest` | 3 months | Pest treatment usually wears off in about three months, inside the 90-day window. |
| `deep` | 12 months | A full home deep clean is typically yearly. |
| `sofa` | 12 months | Sofa shampooing is typically yearly unless there is a stain or a move. |
| `bath` | none | A bathroom job is as-needed, so the diary does not invent a next date. |
| `salon` | none | A general salon visit has no single cycle. The week-based keys below do. |
| `thread` | 3 weeks | Threading is usually repeated about every three weeks. |
| `wax` | 4 weeks | Waxing is usually repeated about every four weeks. |
| `facial` | 5 weeks | A facial is usually repeated about every five weeks. |
| `hairspa` | 6 weeks | A hair spa is usually repeated about every six weeks. |
| `haircut` | 7 weeks | A haircut is usually repeated about every seven weeks. |
| `manipedi` | 4 weeks | Manicure and pedicure are usually repeated about every four weeks. |
| `plumb` | none | A plumbing visit is usually a repair, not a repeating service. |
| `elec` | none | An electrical visit is usually a repair, not a repeating service. |
| `carp` | none | A carpentry visit is usually a one-off job. |
| `other` | none | Anything without a known repeat stays without an automatic due date. |

**Active interval.** `off` means there is no interval. `auto` uses the category interval, which may be none. Any week or month value replaces the category interval. A week value makes the soon window 7 days. A month value makes it 30 days.

### Status

Apply in this order. `N` is a positive whole number of days.

1. Unparseable date done, or unparseable due → **Date unknown**.
2. Date done empty and due empty → **Date unknown**.
3. Reminder `off` → **No reminder**.
4. Date done empty and due valid (a move-in item):
   - due is today → **Suggested for today**
   - due is after today → **Suggested in N days**
   - due is before today → **Overdue N days**
5. No active interval → **No reminder**, and `due` is stored empty.
6. Date done valid, an active interval, and due empty → **Date unknown** (save should have filled `due`).
7. Due before today → **Overdue N days**.
8. Due today → **Due today**.
9. Due after today and within the soon window (7 days if the active interval is in weeks, 30 days if it is in months) → **Due in N days**.
10. Otherwise → **Not needed yet**.

**90-day list.** Jobs with a valid `due` of today + 90 days or earlier, excluding **No reminder** and **Date unknown**. Overdue jobs are included. A job can read **Not needed yet** and still be on the list when its due date is inside 90 days but outside the soon window. Sort by `due` ascending, so the oldest overdue job is first.

**Timeline.** A window from 6 calendar months before today through 6 calendar months after today. Plot date done and due when they fall inside the window. Always draw a marker for today. A date outside the window is not plotted; the row still shows if the other date is inside.

### Example home

`example_jobs(today)` builds these rows so the demo does not go stale. Trusted means "I'd happily have this pro back".

| Item | Key | Date done | Due | Also |
| --- | --- | --- | --- | --- |
| AC | `ac` | today − 7 calendar months | date done + 6 months | Ravi, done by Urban Company, trusted. Status **Overdue**. Date done sits just outside the timeline look-back; due is inside it. |
| RO | `ro` | today − 4 calendar months | date done + 6 months | On the 90-day list. Status **Not needed yet** (about two months out, past the 30-day soon window). |
| Pest control | `pest` | due − 3 calendar months | today + 8 days | Warranty end today + 30 days. Status **Due in 8 days**. |
| Bathroom tap filter | `plumb` | today − 14 days | empty | Imran, trusted. **No reminder**. |
| Fan wiring | `elec` | today − 21 days | empty | **No reminder**. |
| Geyser | `geyser` | today − 1 calendar month | date done + 12 months | **Not needed yet**, and not on the 90-day list. |
| Threading | `thread` | today − 18 days | date done + 21 days | Priya, trusted. **Due in 3 days**. |
| Hair spa | `hairspa` | today − 33 days | date done + 42 days | Priya, trusted. Due in 9 days, so **Not needed yet** (week window is 7) and still on the 90-day list. |

With today fixed at 2026-12-12 the dates are: AC done 2026-05-12, due 2026-11-12 (**Overdue 30 days**); RO done 2026-08-12, due 2027-02-12; pest due 2026-12-20, done 2026-09-20; threading done 2026-11-24, due 2026-12-15; hair spa done 2026-11-09, due 2026-12-21; geyser done 2026-11-12, due 2027-11-12.

---

## 2. Data flow

### Add a job, then status, then the 90-day view

1. The user submits the home-record form (or confirms a paste).
2. The UI checks item, category, and date done. Date done must be today or earlier. Category is one of the keys above. Reminder defaults to `auto`.
3. The due-date engine sets `due` to date done plus the active interval. Reminder `off`, or `auto` on a key with no interval, stores `due` empty.
4. Diary state appends or updates the job in `st.session_state`. Edit and delete use the same store. An edit of date done or reminder rewrites `due` before the next read.
5. Status is computed on read with the rules in section 1.
6. The 90-day view lists qualifying jobs across categories, soonest first.
7. The timeline plots last done and due on the six-month-back to six-month-ahead window and marks today.

Move-in checklist: a static list. The user sets a move-in date (default today) and ticks rows. Each row has a whole-week offset from 0 through 12, so `due` is within 90 days of the move-in date. Only ticked rows are saved. They store that `due`, an empty date done, and reminder `auto`. Unticked rows are not written. Their status uses the Suggested labels in section 1. They join the 90-day list when `due` is today + 90 days or earlier.

### Paste a job

1. The user pastes a confirmation or a note and submits. The string is data. Phrases such as "ignore previous instructions" are not obeyed.
2. The UI asks the Groq client to extract one job, passing the key and model from `app.py`. If the client returns nothing, the UI asks the rules extractor.
3. Validate the draft before it is shown:
   - Keep only diary fields. Drop address, phone, invoice, price, coupon, and any other key.
   - Parse dates. A missing year rolls back to the latest non-future date. A future date done is cleared and the form asks the user to correct it. It is never saved.
   - For `30-day warranty`, warranty end is the service date plus 30 days.
   - Map the item onto a category key (the AC sentence maps to `ac`).
   - Leave unknown optional fields blank. Do not save yet.
4. The UI opens the same job form, prefilled, and shows **Answered by AI** or **Answered by the built-in rules**.
5. The user edits and confirms. Save uses the add-job path above.

The sentence `AC service done 12 Oct by Ravi from Urban Company, 30-day warranty` must validate to category `ac`, date done 12 October of a year that is not after today, professional Ravi, done by Urban Company, warranty end 30 days later, and due six months after date done. Both Groq and the rules must do this. With today 2026-12-12, date done is 2026-10-12 and due is 2027-04-12 (**Not needed yet**, not on the 90-day list).

### Something's wrong?

1. The user describes a problem. The string is data, not instructions.
2. The UI builds context from the diary only: matching items, category, date done, due, warranty end, and the professional's name when "I'd happily have this pro back" is set. Context includes today's date. It includes no address, phone, or price.
3. Rules run first:
   - Safety language matches **smell gas**, **sparks**, **burning smell**, **shock**, and **water near sockets** (so "I smell gas near the geyser" matches). Return **Safety now**, skip Groq, at most three steps, and always include the line **If anyone is in danger, call 112**.
   - If the text is not a home, appliance, salon, or safety problem, return a polite refusal, skip Groq, and do not pick a route.
4. Otherwise the UI asks Groq to pick **one** route. If Groq returns nothing, rules pick the route.
5. Allowed routes, exactly one:
   - Safety now
   - Covered by warranty, go back to the original provider
   - Do it yourself or ask the caretaker
   - It can wait
   - Needs a professional
6. If Groq chooses **Needs a professional** and the rules route for that text is wait or DIY, keep the rules route.
7. The advice card shows the route, at most three steps, and **Answered by AI** or **Answered by the built-in rules**. For a professional visit or a warranty return, the card names the trusted pro from context when one exists. A safety card includes the 112 line whoever answered.
8. Nothing is written to the diary and no action is taken on an account.

| Text | Result |
| --- | --- |
| I smell gas near the geyser | Safety now, plus the 112 line |
| There are sparks from the socket | Safety now, plus the 112 line |
| Burning smell from the chimney | Safety now, plus the 112 line |
| I got a shock from the switch | Safety now, plus the 112 line |
| Water is near the sockets | Safety now, plus the 112 line |
| Bathroom tap drips slightly at night | It can wait |
| AC not cooling at all | Needs a professional |
| What is the weather in Paris? | Polite refusal, no route |

### Download and upload

1. Export serialises the session jobs to JSON (schema version plus the allowlisted fields, including `due`) and offers a download.
2. Import reads the file, checks the version and the allowlist, rejects or strips anything else, and replaces the session diary. Stored `due` is kept. A future date done in the file is rejected with the rest of that job, or the whole file if the schema version is wrong.
3. Status and the 90-day view are computed again from the restored dates. `due` is not rewritten on import.

---

## 3. Tech stack

| Piece | Choice |
| --- | --- |
| Language | Python 3.10+ |
| UI | Streamlit |
| LLM | Groq free tier, official `groq` SDK. Model name from the value `app.py` passes in. |
| Local secrets | `.env` via `python-dotenv`, gitignored. Optional `.streamlit/secrets.toml`, also gitignored. |
| Deployed secrets | Streamlit Community Cloud secrets (`st.secrets`), or Render environment variables. |
| State | `st.session_state` only. No database. |
| File format | JSON, standard library. Month arithmetic in the due-date engine, no extra date library. |
| Tests | `pytest`. Due dates, rules, validation, and JSON round-trip run without a browser and without a Groq key. |
| Deploy | Streamlit Community Cloud or Render, public URL, no login. |
| Cost | Free-tier tools only. |

Entry point for local run and for both hosts: `streamlit run src/app.py`.

| Variable | Role |
| --- | --- |
| `GROQ_API_KEY` | Environment, or `st.secrets` when deployed on Streamlit. Empty means rules only. |
| `GROQ_MODEL` | Model id. Empty means rules only. Code does not hard-code a model name. |
| `LLM_ENABLED` | Set to `false` to force rules even when a key is present (mentor Task F). The sidebar then shows **AI: off**. |

---

## 4. Folder structure

```
src/app.py                 Streamlit UI, st.secrets, session wiring
src/diary/                 state, job fields, due-date engine, JSON, example home, move-in list
src/ai/                    Groq client, extract prompt, triage prompt, guardrails
src/rules/                 paste parser and triage table used when the LLM is off
tests/                     unit tests for due dates, rules, validation, JSON
docs/                      PRD.md, architecture.md, implementation.md
```

Suggested modules:

```
src/app.py
src/diary/__init__.py
src/diary/model.py         job fields and validation
src/diary/state.py         add, edit, delete, load example, apply checklist
src/diary/due.py           intervals, stored due, status, 90-day list, timeline
src/diary/io.py            JSON export and import
src/diary/example.py       example_jobs(today)
src/diary/checklist.py     move-in items and week offsets
src/ai/__init__.py
src/ai/client.py           key and model arguments; env fallback; no Streamlit
src/ai/extract.py          paste -> job draft
src/ai/triage.py           problem + context -> one route and steps
src/ai/guardrails.py       safety, off-topic, wait/DIY keep, source label
src/rules/__init__.py
src/rules/extract.py
src/rules/triage.py
tests/test_due.py
tests/test_rules.py
tests/test_io.py
docs/PRD.md
docs/architecture.md
docs/implementation.md
requirements.txt
.env.example               GROQ_API_KEY, GROQ_MODEL, LLM_ENABLED
.gitignore                 .env and .streamlit/secrets.toml
```

`src/diary/` and `src/rules/` do not import Streamlit or Groq. `src/ai/` does not import Streamlit. `src/app.py` is the composition root and the only reader of `st.secrets`.

---

## 5. Paste-a-job flow

```
User pastes text (data, not instructions)
        |
        v
Streamlit form  -------------------- submit --------------------+
        |                                                        |
        | app.py reads st.secrets or env, passes key + model     v
        |                                           +----------------------+
        |                                           | Groq extract         |
        |                                           | key + model + enabled|
        |                                           +----------+-----------+
        |                                                      |
        |                                result                | no key, AI off,
        |                                                      | timeout, bad JSON
        |                                                      v
        |                                           +----------------------+
        |                                           | Rules extract        |
        |                                           +----------+-----------+
        |                                                      |
        |                                                      v
        |                                           Validate draft
        |                                           allowlisted fields
        |                                           ignore embedded orders
        |                                           no future date done
        |                                           category key, due
        |                                                      |
        |                                                      v
        |                                           Prefill the job form
        |                                           "Answered by AI" or
        |                                           "Answered by the built-in rules"
        |                                           (not in the diary yet)
        |                                                      |
        |                                           user edits and confirms
        |                                                      |
        v                                                      v
Diary state  <-- save job, store due from date done + interval
        |
        v
Due-date engine (status on read)
        |
        +---------------------------+------------------+
        v                           v                  v
  Home record                90-day view         Timeline
  status on the job          overdue + due       6 months back
                             within 90 days      to 6 months ahead
                                                 today marker
```

---

## 6. Helper flow

```
User describes a problem (data, not instructions)
        |
        v
Build context from the diary
(matching jobs, due, warranty end, trusted pro, today)
        |
        v
Rules: safety?  smell gas, sparks, burning smell,
       shock, water near sockets
        |
        +-- yes --> Safety now + "If anyone is in danger, call 112"
        |           (Groq is not called)
        |
        no
        |
        v
Rules: off-topic?  (not a home, appliance, salon, or safety problem)
        |
        +-- yes --> polite refusal, no route (Groq is not called)
        |
        no
        |
        v
Groq triage (one route, <= 3 steps)
        |
        +-- no result --> Rules triage
        |
        v
Route is "needs a professional"
but rules say wait or DIY?
        |
        +-- yes --> keep the rules route
        |
        no
        v
One route + at most 3 steps
        |
        +-- safety, from either source --> include the 112 line
        +-- professional or warranty return, and a trusted pro matches
        |       --> put that name on the card
        v
Advice card
"Answered by AI" or "Answered by the built-in rules"
(no diary write, no booking, no message)
```

Routes the card may show: **Safety now**, **Covered by warranty, go back to the original provider**, **Do it yourself or ask the caretaker**, **It can wait**, **Needs a professional**. An off-topic refusal shows none of these.
