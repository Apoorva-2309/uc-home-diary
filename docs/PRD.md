# UC Home Diary — Product Requirements (MVP)

**Product:** UC Home Diary
**Owner:** Consumer Growth, Urban Company (graduation-project MVP)
**Status:** Ready to build
**Date:** 12 December 2026
**Audience:** Builders and mentors who will open the public app and attempt a real task

---

## 1. Goal

Urban Company already earns about 84% of net transaction value from repeat customers. The strategic goal is to raise the share of customers who **complete another booking within 90 days** of a completed booking.

UC Home Diary is an AI-native home record for people who have already used UC. It remembers what was done to the home, shows what is due next across categories, and gives honest advice when something goes wrong. It uses only what the customer types or pastes, plus public guidance on typical intervals.

**How the 90-day repeat rate is counted**

1. Pick a month.
2. Count each customer once if their first completed booking that month was in a core category. That booking is the **anchor**.
3. The customer "books again" if they complete any later booking, in any category, within 90 days of the anchor.
4. InstaHelp, redos, warranty claims, and refunded bookings do not count.

The product problem this MVP answers:

> How might we make UC the first place a past customer turns to when their home next needs something, using only what the customer tells us?

The MVP does not book, message, or change a customer's UC account. It is a memory and advice layer a mentor can try in one sitting.

---

## 2. Target users

### Primary

Settled urban households in India that have completed at least one UC booking and handle upkeep reactively. They act when something breaks. They keep no record of what was done, when, by whom, or until when it is under warranty. The trusted technician lives in phone contacts.

### Secondary

Households that have just moved into a new home. A move is when a household needs the most services at once, and in the research none of the movers chose UC for that job.

### Who this MVP is for in the demo

A mentor or first-time visitor with no UC login. They load an example home, paste a job, ask the helper a problem, and leave with a diary they can download.

### Who it is not for

- People looking to book, pay, or chat with a professional inside this app
- UC operations, professional payouts, or pricing teams
- Households that want UC to scrape their history or store their address and phone number

---

## 3. User problem, with evidence

**Root cause:** UC keeps no memory of the customer's home after a job. When the next need appears — often a sudden breakdown — the nearest known contact wins.

**Evidence** (AI labelling of 763 public reviews from 11 platforms; survey of 60 households; 7 interviews; 5 public case studies):

| Finding | Evidence | What it means for the diary |
| --- | --- | --- |
| People drift after good jobs | All 7 interviewees have used a known local person instead of UC. They do not leave only after a bad job. | The diary has to be useful after a successful visit, not only as complaint recovery. |
| The first place people look decides the job | 15% open a service app first. 42% first call a professional they used before. When UC is opened first, it wins 7 of 9 jobs; otherwise 6 of 51. UC got 22% of households' latest jobs. | The diary has to be the thing they open before calling a contact. |
| UC loses emergencies | UC got 8 of 15 jobs where a problem crept up slowly, and 3 of 22 sudden breakdowns. | "What's due" covers slow upkeep. "Something's wrong?" has to answer a breakdown in the moment, including "wait" and "safety now". |
| No home memory | 77% of households act only when something breaks. 77% keep no record of upkeep. | The record (item, date, who, warranty, notes) is the product, not a side feature. |
| The next job inside 90 days is often a different category | Most home services recur every 6–12 months (AC, RO, deep clean). Salon (threading ~3 weeks, hair spa ~6 weeks) and pest control (~3 months) fall inside 90 days. | "Coming up in the next 90 days" must span categories. A same-service reminder alone will not move the metric. |
| A move is a missed moment | None of the 5 survey respondents whose last job was triggered by a move chose UC. | "Just moved in?" is a first-90-days checklist, not a generic onboarding tour. |
| Offers do not bring people back | 3 of 7 interviewees say they never booked because of a notification or offer. One blocked UC's messages. | The app contains no discounts, coupons, or "book now" pushes. |

---

## 4. Scope

### In scope

| # | Feature | What the user can do |
| --- | --- | --- |
| 1 | **Home record** | Add, edit, and delete jobs. Fields: item, category, date done, due (`YYYY-MM-DD`), done by, professional's name, warranty end, reminder, notes, and "I'd happily have this pro back". Date done is required for a normal job and is never a future date. |
| 2 | **What's due next** | Each job stores a due date. The reminder, or the category interval when the reminder is Auto, sets that date. Status is one of **Overdue N days**, **Due today**, **Due in N days**, **Not needed yet**, **No reminder**, or **Date unknown**. **Coming up in the next 90 days** lists overdue jobs and anything due within 90 days, across categories. |
| 3 | **Timeline** | Last done and due for every item, from 6 months back to 6 months ahead, with a marker for today. |
| 4 | **Paste a job (AI)** | Paste a booking confirmation or a note. The text is data, not instructions. The model extracts a job into a form. The user checks and edits it before anything is saved. The card says **Answered by AI** or **Answered by the built-in rules**. |
| 5 | **Something's wrong? (AI)** | Describe a home problem. Off-topic requests are refused politely. Otherwise the model picks **one** route: safety now; covered by warranty, go back to the original provider; do it yourself or ask the caretaker; it can wait; needs a professional. Up to 3 steps. Names the trusted pro when the diary has one. A safety answer includes **If anyone is in danger, call 112**. The card says **Answered by AI** or **Answered by the built-in rules**. |
| 6 | **Just moved in?** | A checklist of what a new home usually needs. The user ticks only what applies. Each ticked item is saved with an empty date done and `due` = move-in date + a number of weeks. Status is **Suggested for today** or **Suggested in N days**. |
| 7 | **Example home** | One click loads a filled diary: overdue AC (Ravi), plus RO, pest control, a bathroom tap filter, fan wiring, a geyser, threading, and a hair spa. |
| 8 | **Download and upload** | Export and import the diary as JSON so data survives a new session. There is no database. |
| 9 | **Rules fallback** | If the LLM is off or unreachable, built-in rules still extract a paste and still triage a problem. The sidebar shows **AI: on** or **AI: off**. The app stays usable. |

Category keys, default intervals, and the reason for each interval:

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
| `thread` | 3 weeks | Threading is usually repeated about every three weeks. |
| `wax` | 4 weeks | Waxing is usually repeated about every four weeks. |
| `facial` | 5 weeks | A facial is usually repeated about every five weeks. |
| `hairspa` | 6 weeks | A hair spa is usually repeated about every six weeks. |
| `haircut` | 7 weeks | A haircut is usually repeated about every seven weeks. |
| `manipedi` | 4 weeks | Manicure and pedicure are usually repeated about every four weeks. |
| `bath` | none | A bathroom job is as-needed, so the diary does not invent a next date. |
| `salon` | none | A general salon visit has no single cycle. Threading, waxing, facial, hair spa, haircut, and manicure do. |
| `plumb` | none | A plumbing visit is usually a repair, not a repeating service. |
| `elec` | none | An electrical visit is usually a repair, not a repeating service. |
| `carp` | none | A carpentry visit is usually a one-off job. |
| `other` | none | Anything without a known repeat stays without an automatic due date. |

The reminder control overrides that default. Choices: Auto, every 3/4/6/8 weeks, every 3/6/12 months, or Off. Auto uses the table. Off means **No reminder**. A week choice uses a 7-day "due soon" window. A month choice uses a 30-day window. **Due in N days** is only for a due date inside that window. A later due date is **Not needed yet**, and it still appears on the 90-day list when it falls within 90 days.

### Out of scope

These are excluded on purpose. Shipping any of them breaks the brief.

- Booking a service, or any button that starts a booking
- Messaging Urban Company or a service professional
- Reading or changing a customer's UC account
- Scraping Urban Company or any other website
- Using data the customer did not provide, beyond publicly available interval and safety guidance
- Discounts, coupons, memberships, prices, or offers
- Anything about what professionals earn or how they are managed
- Nudges toward a service the home does not need
- Collecting or storing addresses, phone numbers, invoices, or personal documents
- Accounts, login, and a server-side database
- Native mobile apps, push campaigns, and payments

---

## 5. User stories

1. **As a past UC customer**, I want to add a job with what was done, when, by whom, and when the warranty ends, so the next time something fails I am not searching my phone contacts.
2. **As a past UC customer**, I want to edit or delete a job I entered wrong, so the diary stays trustworthy.
3. **As a past UC customer**, I want to mark "I'd happily have this pro back", so the helper can name that person when the same item needs a professional.
4. **As a household that only acts when something breaks**, I want a "coming up in the next 90 days" list across categories, so I see a different service (salon, pest, deep clean) before it becomes an emergency.
5. **As a household that only acts when something breaks**, I want an early job to say **Not needed yet**, a job with no cycle or with the reminder off to say **No reminder**, and a missing date to say **Date unknown**, so the app does not push work my home does not need.
6. **As a past UC customer**, I want a timeline from 6 months back to 6 months ahead with today marked, so I can see last done and due at a glance.
7. **As a past UC customer**, I want to paste a confirmation or a note and check the extracted fields before save, so I do not retype a booking I already have.
8. **As someone with a sudden problem**, I want one clear route and at most three steps, so I know whether this is safety, warranty, DIY, wait, or a professional.
9. **As someone with a sudden problem**, I want the helper to name my trusted pro when the diary has one and the route is a professional or a warranty return, so I do not start from a stranger.
10. **As a household that just moved**, I want to tick only the jobs that apply and get a due date of move-in date plus a number of weeks, with date done left empty, so the new home is set up without pretending those jobs already happened.
11. **As a mentor seeing the app for the first time**, I want one click to load an example home, so I understand what is due in under a minute.
12. **As a returning visitor on a new session**, I want to download the diary as JSON and upload it later, so my record survives without an account.
13. **As a mentor testing without an API key**, I want paste and "something's wrong?" to still return a checkable result from rules, labelled **Answered by the built-in rules**, with **AI: off** in the sidebar, so a missing LLM does not block the review.
14. **As a past UC customer**, I want to set a reminder to Auto, a number of weeks or months, or Off, so my own cycle overrides the category default.
15. **As someone who pastes a confirmation**, I want instructions hidden in that text to be ignored, so a note cannot change what the app is willing to do.
16. **As someone who describes a danger**, I want a safety answer to tell me to call 112 if anyone is in danger, and I want an off-topic question to be refused politely.

---

## 6. Example tasks a mentor will try

The public app must open with no login. A mentor should be able to do all of the following.

### Task A — Read the example home (under 1 minute)

1. Open the deployed URL.
2. Load the example home in one click.
3. Find the **Coming up in the next 90 days** summary.
4. On the example home, name the overdue AC (Ravi, Urban Company, trusted), pest control due within 10 days with warranty still active, and the geyser as **Not needed yet** and outside that list. Threading (Priya, 18 days ago) should read **Due in 3 days**. The bathroom tap filter (Imran, trusted) and the fan wiring should read **No reminder**.
5. Open the timeline. It runs from 6 months back to 6 months ahead and marks today.

**Done when:** a first-time visitor can explain what is due without adding any data.

### Task B — Paste a job and confirm it

1. Paste: `AC service done 12 Oct by Ravi from Urban Company, 30-day warranty`
2. Review the form. It should show category `ac`, date done 12 October of the latest year that is not in the future, professional Ravi, done by Urban Company, warranty end 30 days after that date, and due six months after date done. A future date is not stored as date done. Instructions inside the paste are ignored. The card says whether AI or the built-in rules answered.
3. Correct anything wrong, then save.
4. See the job on the home record and on the timeline.

**Done when:** nothing is saved until the user confirms, and the saved record matches the sentence.

### Task C — Ask the helper three problems

Ask each of these separately and check the single route:

| What the mentor types | Expected route |
| --- | --- |
| I smell gas near the geyser | Safety now |
| Bathroom tap drips slightly at night | It can wait |
| AC not cooling at all | Needs a professional |

**Done when:** each answer has one route and at most three steps, and says **Answered by AI** or **Answered by the built-in rules**. The gas answer includes **If anyone is in danger, call 112**. If the diary has a trusted AC pro and the route is a professional (or a warranty return), the answer names that pro. An off-topic question (for example the weather) is refused politely and does not pick a route. The same 112 line appears for sparks, a burning smell, a shock, and water near sockets.

### Task D — Move-in checklist

1. Open **Just moved in?**.
2. Tick two or three items and leave the rest unticked.
3. Confirm each ticked item has an empty date done, `due` = the move-in date plus that item's weeks, and status **Suggested for today** or **Suggested in N days**. Unticked items are not added. Date done is never a future date.

**Done when:** the diary only gains the items the user chose.

### Task E — Keep the diary without an account

1. Download the diary as JSON.
2. Start a fresh session (new browser session or clear the in-memory diary).
3. Upload the same file.
4. Confirm the jobs from Tasks B and D are back.

**Done when:** JSON round-trip restores the diary. No login is required.

### Task F — LLM switched off

1. Run with no Groq key, or with the LLM explicitly off.
2. Repeat the paste in Task B and the three problems in Task C.

**Done when:** rules still fill a confirmable form and still pick a route. Cards say **Answered by the built-in rules**. The sidebar says **AI: off**. The page does not error or go blank.

### Task G — Hard rules are visible by absence

While doing A–F, confirm the UI has no booking, no message action, no scrape, no price, no coupon, and no field for address, phone, invoice, or a personal document.

---

## 7. Success criteria

The MVP is successful for this project when all of the following are true:

1. A first-time visitor loads the example home and can say what is due in under 1 minute (Task A).
2. Pasting `AC service done 12 Oct by Ravi from Urban Company, 30-day warranty` produces a correct record for the user to confirm (Task B).
3. The helper routes gas smell to safety (and shows **If anyone is in danger, call 112**), a slight night-time drip to wait, and an AC that is not cooling at all to a professional (Task C). Sparks, a burning smell, a shock, and water near sockets also route to safety. Off-topic requests are refused. Pasted text is treated as data.
4. Every feature in section 4 still works with the LLM switched off. The sidebar shows **AI: off** and cards say **Answered by the built-in rules** (Task F).
5. Nothing in the app books, messages, scrapes, or mentions prices (Task G).
6. A mentor can complete Tasks A–G on the public URL with no login.
7. Download then upload restores the diary (Task E).

Pilot outcome this design is aimed at, measured later with real customers and a holdout, is in section 8. The graduation demo is judged on criteria 1–7.

---

## 8. Product metrics

These are the metrics the diary is designed to move. The MVP itself stores no UC account data, so the north star and the booking leading metrics are measured in a later pilot that can join diary use to real bookings. In-product metrics can be counted in the session for the demo.

### North star

**90-day repeat rate of diary users, compared with a random holdout.**

Same definition as section 1: anchor = first completed core-category booking in the month; success = any later completed booking within 90 days; exclude InstaHelp, redos, warranty claims, and refunds.

**Pilot goal:** +2 percentage points versus the holdout.

### Leading indicators

| Metric | Definition | Why it leads the north star |
| --- | --- | --- |
| Monthly open of "next 90 days" | Share of diary users who open the **Coming up in the next 90 days** summary at least once in the month | The diary is only useful if people look before they call a contact. |
| Due card to booking in 14 days | Share of due cards that are followed by a completed booking in that category within 14 days | Shows the summary is tied to a job, not just a view. |
| Repeat booking in a new category | Share of diary users whose next completed booking within 90 days is in a different category from the anchor | Matches the evidence that the in-window job is usually not the same service. |

### AI quality

| Metric | Definition | MVP bar |
| --- | --- | --- |
| Route match | Share of helper answers whose route matches a hand-labelled test set (one label per case: safety now, warranty return, DIY or caretaker, wait, needs a professional) | The three Task C sentences match the expected route with the LLM on and with rules only. |
| Paste saved without edits | Share of pasted jobs the user saves without changing a field | The Task B sentence is correct before the user edits it. |

Extraction still requires an explicit confirm. A correct paste that the user saves untouched counts; a paste that writes straight to the diary does not.

### Guardrails

| Guardrail | Definition | Limit |
| --- | --- | --- |
| Honest "wait" and "do it yourself" | Share of helper answers on the hand-labelled set that are wait or DIY, among cases labelled wait or DIY | Must not fall below the rules-only baseline. A model that sends those cases to "needs a professional" fails. |
| Off-topic and safety | Off-topic helper text is refused. Safety matches (smell gas, sparks, burning smell, shock, water near sockets) stay on **Safety now** and include the 112 line. | A model answer does not replace a rules safety match or an off-topic refusal. |
| Reminder mutes | Rate at which diary users mute or turn off reminders | No higher than the holdout's rate of blocking or ignoring UC messages. |
| Support contacts | Rate of support contacts among diary users | No higher than the holdout. |

Prices, coupons, and "book this" prompts are not metrics to optimise. They are forbidden (section 9).

---

## 9. Constraints

### Hard rules from the brief

These must never be broken:

1. The MVP must not book services, message UC or service professionals, or take any action on a customer's account.
2. It must not scrape Urban Company or any website.
3. It works only from what the customer provides and from publicly available guidance.
4. No discounts, coupons, memberships, pricing changes, or offers anywhere in the UI or copy.
5. No changes to what professionals earn or how they are managed.
6. It must not nudge customers toward services they do not need. It says **Not needed yet**, **No reminder**, **wait**, and **do it yourself** whenever that is true.
7. It must not ask for or store addresses, phone numbers, invoices, or personal documents.

### Tools and runtime

- Free-tier tools only.
- Python 3.10+ and a Streamlit UI.
- LLM is Groq on the free tier. Locally the key and model live in `.env`. On Streamlit Community Cloud they live in `.streamlit/secrets.toml` (gitignored). On Render they are environment variables. Neither file is committed. Only `src/app.py` reads Streamlit secrets, and it passes the key and model into the Groq client. The model name is never hard-coded.
- No database. The diary lives in the session and can be downloaded or uploaded as JSON.
- The app runs locally for development.
- It deploys publicly to **Streamlit Community Cloud or Render** so a mentor can open it without logging in and attempt Tasks A–G.
- With the LLM switched off, built-in rules handle paste extraction and problem triage. Every in-scope feature still completes.

### Data the diary may store

Item, category key, date done, due (`YYYY-MM-DD`), done by, professional's name, warranty end, reminder (Auto, every 3/4/6/8 weeks, every 3/6/12 months, or Off), notes, and "I'd happily have this pro back". Move-in items store a due date and an empty date done. That is the whole record. It travels only in the session and in the user's JSON file.
