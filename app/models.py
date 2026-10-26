"""
models.py — the "shape" of every piece of data in the auditor.

LESSON: Define your data contracts FIRST.
Every stage of the pipeline (fetch -> pagespeed -> checks -> LLM -> PDF)
passes typed objects to the next stage. Pydantic gives us:
  1. Validation   — bad data fails loudly at the boundary, not deep inside.
  2. Serialization — .model_dump_json() gives us API responses + DB storage for free.
  3. Documentation — FastAPI turns these into the /docs page automatically.
  4. LLM structured output (Day 3) — we'll hand these same schemas to the LLM
     and force it to answer in exactly this shape.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


# ---------------------------------------------------------------------------
# Enums — a closed set of allowed values. Typos become errors, not silent bugs.
# Inheriting from `str` means they serialize as plain strings in JSON.
# ---------------------------------------------------------------------------

class Status(str, Enum):
    PASS = "pass"   # good, nothing to do
    WARN = "warn"   # works, but could be better
    FAIL = "fail"   # a real problem costing the business customers
    INFO = "info"   # neutral fact (e.g. "built with WordPress") or check skipped


class Category(str, Enum):
    PERFORMANCE = "performance"
    SEO = "seo"
    MOBILE = "mobile"
    TRUST = "trust"      # trust & conversion: can a visitor contact / believe you?
    TECH = "tech"
    DESIGN = "design"    # judged by the vision LLM from screenshots (ai/judge.py)


class AuditState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Stage 1 output: what the browser saw.
# ---------------------------------------------------------------------------

class LinkCheck(BaseModel):
    url: str
    status_code: int | None  # None = request itself failed (DNS, timeout...)


class ExtraPage(BaseModel):
    """An inner page (contact/about/section) rendered so trust checks see what visitors see."""
    url: str
    status_code: int | None
    html: str = Field(repr=False)


class PageSnapshot(BaseModel):
    """Everything Playwright collected. Checks read from this; they never hit the network."""

    requested_url: str
    final_url: str                      # after redirects (http -> https, www, etc.)
    status_code: int | None
    html: str = Field(repr=False)       # repr=False keeps logs readable
    load_ms: int                        # wall-clock time to 'load' event (rough, PSI is the real number)
    desktop_screenshot: str | None = None   # file path
    mobile_screenshot: str | None = None
    mobile_horizontal_scroll: bool | None = None
    console_errors: list[str] = []      # JavaScript errors (uncaught exceptions + console.error)
    broken_resources: list[str] = []    # images/scripts/css that returned 4xx/5xx, as "404 https://..."
    robots_txt_status: int | None = None
    robots_txt: str | None = Field(default=None, repr=False)
    sitemap_status: int | None = None
    sitemap_urls: list[str] = []
    extra_pages: list[ExtraPage] = []   # inner pages; trust checks search these too
    checked_links: list[LinkCheck] = []


# ---------------------------------------------------------------------------
# Stage 2 output: Google PageSpeed Insights (Lighthouse) numbers.
# ---------------------------------------------------------------------------

class Opportunity(BaseModel):
    id: str
    title: str
    savings_ms: float | None = None


class PageSpeedResult(BaseModel):
    strategy: str                       # "mobile" | "desktop"
    performance_score: int | None       # 0-100
    lcp_ms: float | None                # Largest Contentful Paint
    cls: float | None                   # Cumulative Layout Shift
    tbt_ms: float | None                # Total Blocking Time
    fcp_ms: float | None                # First Contentful Paint
    speed_index_ms: float | None
    total_bytes: int | None
    opportunities: list[Opportunity] = []


# ---------------------------------------------------------------------------
# Stage 3 output: one result per rule check.
# ---------------------------------------------------------------------------

class CheckResult(BaseModel):
    id: str                 # stable machine id, e.g. "seo.meta_description" — evals key off this
    category: Category
    title: str              # human label
    status: Status
    value: Any = None       # the raw measured thing (e.g. the title text, the LCP number)
    detail: str             # what we found, in plain English
    fix: str | None = None  # what to do about it (None when it passed)
    weight: int = 1         # importance 1-3; the Day-3 scoring engine uses this


# ---------------------------------------------------------------------------
# Stage 4 output: scores (see scoring.py for the rules).
# ---------------------------------------------------------------------------

class CategoryScore(BaseModel):
    score: int          # 0-100
    grade: str
    checks_scored: int
    fails: int
    warns: int


class AuditScore(BaseModel):
    overall: int                            # 0-100
    grade: str                              # Excellent / Good / Needs work / Poor
    categories: dict[str, CategoryScore]
    top_issues: list[str]                   # check ids, biggest impact first
    missing: list[str] = []                 # categories with no scorable data (partial score)


# ---------------------------------------------------------------------------
# The whole audit — this is what the API returns and what we store.
# ---------------------------------------------------------------------------

def _now() -> datetime:
    return datetime.now(timezone.utc)


class Audit(BaseModel):
    id: str
    url: str
    state: AuditState = AuditState.QUEUED
    created_at: datetime = Field(default_factory=_now)
    finished_at: datetime | None = None
    duration_ms: int | None = None
    final_url: str | None = None
    desktop_screenshot: str | None = None
    mobile_screenshot: str | None = None
    pagespeed: dict[str, PageSpeedResult] = {}   # keyed by strategy
    checks: list[CheckResult] = []
    score: AuditScore | None = None
    ai_usage: dict | None = None                  # model, tokens, latency of the LLM call(s)
    warnings: list[str] = []                      # non-fatal problems (e.g. PSI timed out)
    error: str | None = None

    def summary(self) -> dict[str, int]:
        counts = {s.value: 0 for s in Status}
        for c in self.checks:
            counts[c.status.value] += 1
        return counts


# ---------------------------------------------------------------------------
# API request / response bodies.
# ---------------------------------------------------------------------------

class AuditRequest(BaseModel):
    # HttpUrl would reject "nokto.in" (no scheme). Real users type that,
    # so we accept a plain string and normalise it ourselves in urls.py.
    url: str = Field(min_length=3, max_length=2048, examples=["nokto.in"])


class AuditCreated(BaseModel):
    id: str
    state: AuditState
    poll_url: str
