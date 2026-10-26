# Nokto Website Auditor

Give it a URL; it opens the site in a real browser (desktop + mobile), pulls Google PageSpeed data, and runs 32 checks across **performance, SEO, mobile, trust and tech**. It returns structured results plus screenshots, which are the raw material for the AI-written audit report (Day 3–4).

> Status: **Days 1–2 done** (fetch, PageSpeed, rule checks, API, tests). Next up: LLM vision judge + scoring.

## Setup (5 min)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env        # then paste your PSI_API_KEY
```

Get a free PageSpeed key: Google Cloud Console → enable **PageSpeed Insights API** → Credentials → API key.

## Run

```bash
# 1. Terminal, no server (best while developing)
python -m scripts.audit nokto.in --no-psi      # ~10s, browser checks only
python -m scripts.audit nokto.in               # ~40s, includes PageSpeed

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
