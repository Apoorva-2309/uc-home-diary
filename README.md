# UC Home Diary

A local home record for past Urban Company customers. It remembers completed jobs, shows what is due in the next 90 days, and gives one honest answer when something goes wrong. There is no account and no database. The diary lives in the browser session until you download it.

The product notes are in [docs/PRD.md](docs/PRD.md) and [docs/architecture.md](docs/architecture.md).

## Hard rules

This app does not book a service, message Urban Company or a professional, or scrape any website. It does not mention prices, discounts, coupons, or memberships. It does not ask for or store addresses, phone numbers, invoices, or personal documents. Pasted text is data, not instructions.

## Run it locally

Python 3.10 or newer.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\streamlit.exe run src/app.py
```

**Mac**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run src/app.py
```

Open the local URL Streamlit prints. `.env` and `.streamlit/secrets.toml` are gitignored. `src/app.py` reads Streamlit secrets first and the environment second.

| Name | Role |
| --- | --- |
| `GROQ_API_KEY` | Optional. Empty means the built-in rules answer. |
| `GROQ_MODEL` | Model id from Groq. The code does not hard-code a model. |
| `LLM_ENABLED` | Set to `false` to force the rules even when a key is present. The sidebar then shows **AI: off**. |

The app works with no key, and with `LLM_ENABLED=false`. Paste and the helper still answer from the built-in rules.

## Tests

From the project folder, with the virtual environment active:

**Windows**

```powershell
.\.venv\Scripts\python.exe -m pytest
```

**Mac**

```bash
pytest
```

## Deploy

The public URL has no login. Put the key and model in the host, not in git.

**Streamlit Community Cloud**

1. Push this folder to a Git repository the Cloud app can see.
2. New app. Main file: `src/app.py`.
3. In Secrets, set `GROQ_API_KEY` and `GROQ_MODEL`. Add `LLM_ENABLED = "false"` when you want the rules only.

**Render**

Environment variables: `GROQ_API_KEY`, `GROQ_MODEL`, and `LLM_ENABLED` if you want it off.

- Build command: `pip install -r requirements.txt`
- Start command: `streamlit run src/app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
