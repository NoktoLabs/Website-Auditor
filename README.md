# Nokto Website Auditor

Give it a URL; it opens the site in a real browser (desktop + mobile), pulls Google PageSpeed data, and runs 32 checks across **performance, SEO, mobile, trust and tech**. It returns structured results plus screenshots, which are the raw material for the AI-written audit report (Day 3–4).

> Status: **Days 1–3 done**: fetch, PageSpeed, 33 rule checks, 0–100 scoring, Llama 4 vision design review, API, tests. Next up: web UI, PDF report and WhatsApp delivery.

## Setup (5 min)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env        # then paste PSI_API_KEY and LLM_API_KEY
```

Get a free PageSpeed key: Google Cloud Console → enable **PageSpeed Insights API** → Credentials → API key.

AI design review: create an account at any OpenAI-compatible host serving **Llama 4 Maverick** (DeepInfra is the default; Together and OpenRouter work too), put the key in `LLM_API_KEY`, and pick the matching `LLM_BASE_URL` / `LLM_MODEL` block in `.env.example`. Gemini's free tier also works. Without a key, audits still run and the score is marked *partial*.

## Run

```bash
# 1. Terminal, no server (best while developing)
python -m scripts.audit nokto.in --no-psi      # ~10s, browser checks only
python -m scripts.audit nokto.in               # ~45s, includes PageSpeed + AI design review
python -m scripts.audit nokto.in --no-ai       # skip the LLM

# 2. API
uvicorn app.main:app
# open http://127.0.0.1:8000/docs  → POST /audits {"url": "nokto.in"}
# then GET /audits/{id}/summary until state = "done"

# 3. Tests (offline, < 1s)
pytest -q
```

**Windows note:** don't use `uvicorn --reload` on Windows. Playwright needs the Proactor event loop, and reload mode switches it off, which gives `NotImplementedError`. Run without `--reload`, or use WSL.

## Layout

```
app/
  models.py       data contracts (Pydantic) — read this first
  config.py       env-var settings
  urls.py         URL normalising + SSRF protection
  fetch.py        Playwright: HTML, screenshots, JS errors, broken files, robots/sitemap/links
  pagespeed.py    Google PSI client + parser
  checks/         one file per category; each check is a small decorated function
  pipeline.py     runs fetch + PSI in parallel, then checks
  store.py        SQLite persistence
  main.py         FastAPI routes
scripts/audit.py  CLI
tests/            fixture HTML + unit tests
LEARN.md          the "why" behind every decision — read it
```
