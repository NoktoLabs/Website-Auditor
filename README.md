# Nokto Website Auditor

Give it a URL; it opens the site in a real browser (desktop + mobile), pulls Google PageSpeed data, runs 32 rule checks across **performance, SEO, mobile, trust and tech**, asks Claude to review the design from the screenshots (4 more checks), and scores it all 0–100. A mobile-first web page shows the results and unlocks the full report in exchange for a WhatsApp number.

<<<<<<< Updated upstream
> Status: **Days 1–3 done**: fetch, PageSpeed, 33 rule checks, 0–100 scoring, Llama 4 vision design review, API, tests. Next up: web UI, PDF report and WhatsApp delivery.
=======
<<<<<<< Updated upstream
> Status: **Days 1–3 done**: fetch, PageSpeed, 33 rule checks, 0–100 scoring, Llama 4 vision design review, API, tests. Next up: web UI, PDF report and WhatsApp delivery.
=======
> Status: **Day 3 done**: AI design review, scoring, live frontend and the WhatsApp unlock gate. Next up: the AI-written report and PDF (Day 4).
>>>>>>> Stashed changes
>>>>>>> Stashed changes

## Setup (5 min)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
<<<<<<< Updated upstream
cp .env.example .env        # then paste PSI_API_KEY and LLM_API_KEY
=======
<<<<<<< Updated upstream
cp .env.example .env        # then paste PSI_API_KEY and LLM_API_KEY
=======
cp .env.example .env        # then paste PSI_API_KEY and ANTHROPIC_API_KEY
>>>>>>> Stashed changes
>>>>>>> Stashed changes
```

- **PageSpeed key** (free): Google Cloud Console → enable **PageSpeed Insights API** → Credentials → API key.
- **Anthropic key**: console.anthropic.com → API keys. Without one, everything still works; the Design category just shows "no data".
- **NOKTO_WHATSAPP**: Nokto's number (e.g. `919876543210`) for the "Talk to Nokto" buttons.

AI design review: create an account at any OpenAI-compatible host serving **Llama 4 Maverick** (DeepInfra is the default; Together and OpenRouter work too), put the key in `LLM_API_KEY`, and pick the matching `LLM_BASE_URL` / `LLM_MODEL` block in `.env.example`. Gemini's free tier also works. Without a key, audits still run and the score is marked *partial*.

AI design review: create an account at any OpenAI-compatible host serving **Llama 4 Maverick** (DeepInfra is the default; Together and OpenRouter work too), put the key in `LLM_API_KEY`, and pick the matching `LLM_BASE_URL` / `LLM_MODEL` block in `.env.example`. Gemini's free tier also works. Without a key, audits still run and the score is marked *partial*.

## Run

```bash
<<<<<<< Updated upstream
# 1. Terminal, no server (best while developing)
python -m scripts.audit nokto.in --no-psi      # ~10s, browser checks only
python -m scripts.audit nokto.in               # ~45s, includes PageSpeed + AI design review
python -m scripts.audit nokto.in --no-ai       # skip the LLM

# 2. API
=======
# 1. The website + API
>>>>>>> Stashed changes
uvicorn app.main:app
# open http://127.0.0.1:8000        → the audit page (landing → running → results → unlock)
# open http://127.0.0.1:8000/docs   → the API

# 2. Terminal, no server (best while developing)
python -m scripts.audit nokto.in --no-psi --no-ai   # ~10s, browser checks only
python -m scripts.audit nokto.in                    # ~40s, everything incl. score

# 3. Tests (offline, < 1s, no API keys needed)
pytest -q
```

**Windows note:** don't use `uvicorn --reload` on Windows. Playwright needs the Proactor event loop, and reload mode switches it off, which gives `NotImplementedError`. Run without `--reload`, or use WSL.

## API

| Method | Path | What |
|---|---|---|
| POST | `/audits` `{"url": "nokto.in"}` | start an audit → `202 {id, poll_url}` |
| GET | `/audits/{id}` | full audit: `state`, live `progress`, `checks`, `judgement`, `score` |
| GET | `/audits/{id}/summary` | compact: score, grade, problems only |
| GET | `/audits/{id}/screenshots/{desktop\|mobile}` | PNG (available while the audit is still running) |
| POST | `/audits/{id}/unlock` `{"name", "whatsapp", "business_name"}` | saves the lead, unlocks the full report |
| GET | `/meta` | public settings for the frontend |

Leads land in the `leads` table in `data/audits.db`. Sending the report *on WhatsApp* is not wired yet (needs the WhatsApp Business API).

## Layout

```
app/
  models.py       data contracts (Pydantic) — read this first
  config.py       env-var settings
  urls.py         URL normalising + SSRF protection
  fetch.py        Playwright: HTML, screenshots, JS errors, broken files, robots/sitemap/links
  pagespeed.py    Google PSI client + parser
  checks/         one file per category; each check is a small decorated function
  judge.py        Claude vision review of the screenshots -> 4 design checks   (Day 3)
  scoring.py      0-100 per category + overall, grade, top 3 fixes, headline  (Day 3)
  pipeline.py     browser -> AI review, in parallel with PSI; then checks + score
  store.py        SQLite: audits + leads
  main.py         FastAPI routes + serves web/
web/              the frontend: index.html, styles.css, app.js (no build step)
scripts/audit.py  CLI
tests/            fixture HTML + unit tests (checks, scoring, judge, models, urls)
LEARN.md          the "why" behind every decision — read it
```
