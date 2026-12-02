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

import re

from pydantic import BaseModel, Field, HttpUrl, field_validator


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
<<<<<<< Updated upstream
    DESIGN = "design"    # judged by the vision LLM from screenshots (ai/judge.py)
=======
<<<<<<< Updated upstream
    DESIGN = "design"    # judged by the vision LLM from screenshots (ai/judge.py)
=======
    DESIGN = "design"    # judged by the AI vision model from the screenshots (Day 3)
>>>>>>> Stashed changes
>>>>>>> Stashed changes


class AuditState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Step(str, Enum):
    """Progress milestones, in the order the UI lists them. The pipeline appends each
    one to Audit.progress the moment it finishes, so the frontend can tick them live."""
    OPEN = "open"                 # page loaded in the desktop browser
    SCREENSHOTS = "screenshots"   # desktop + mobile screenshots on disk
    GOOGLE = "google"             # robots.txt, sitemap, internal links checked
    PHONE = "phone"               # mobile pass done (sideways-scroll test)
    PAGESPEED = "pagespeed"       # Google PageSpeed answered (or gave up)
    AI = "ai"                     # AI design review done (or skipped)
    SCORE = "score"               # checks run + scores calculated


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
<<<<<<< Updated upstream
=======
<<<<<<< Updated upstream
>>>>>>> Stashed changes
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
<<<<<<< Updated upstream
=======
=======
# Stage 4 output: the AI design review (judge.py).
# These classes double as the LLM's output schema: we hand UXJudgement's JSON
# schema to Claude as a tool, so it MUST answer in exactly this shape.
# The Field descriptions are part of the prompt — the model reads them.
# ---------------------------------------------------------------------------

class CriterionScore(BaseModel):
    score: int = Field(ge=1, le=5, description="1 = very poor, 3 = acceptable, 5 = excellent")
    reason: str = Field(description="One plain-English sentence a shop owner understands, "
                                    "pointing at something visible in the screenshots.")
    fix: str | None = Field(default=None, description="One concrete action. Null when score >= 4.")


class UXJudgement(BaseModel):
    business_summary: str = Field(
        description="What a first-time visitor thinks this business does, in 3-8 words, "
                    "e.g. 'Water purifier sales and service'. Say 'Unclear' if you can't tell.")
    biggest_visual_issue: str = Field(
        description="The single most costly visual/UX problem, in under 15 words, "
                    "e.g. 'No visible way to contact them without scrolling'.")
    cta_clarity: CriterionScore = Field(
        description="Is there ONE obvious next step (call / WhatsApp / book / buy) in the first "
                    "screen, on BOTH desktop and mobile?")
    offer_clarity: CriterionScore = Field(
        description="Within 5 seconds, can a visitor tell what is offered, for whom, and where?")
    design_freshness: CriterionScore = Field(
        description="Does it look current (2024+) and professionally made, or dated / template-like?")
    trust_feel: CriterionScore = Field(
        description="Does it look like a real, established business: real photos, proof, "
                    "consistent branding, no broken or placeholder content?")
    model: str | None = None  # filled in by our code, not the LLM


# ---------------------------------------------------------------------------
# Stage 5 output: scores (scoring.py). Pure arithmetic over CheckResults.
# ---------------------------------------------------------------------------

class CategoryScore(BaseModel):
    category: Category
    score: int | None             # 0-100, None = not enough data to score fairly
    grade: str | None             # Excellent | Good | Needs work | Poor
    passed: int = 0
    warned: int = 0
    failed: int = 0
    total: int = 0                # checks in this category (incl. info)


class AuditScore(BaseModel):
    overall: int | None
    grade: str | None
    partial: bool = False         # True when a category couldn't be scored
    missing: list[Category] = []  # which ones, e.g. [performance] when PageSpeed timed out
    categories: list[CategoryScore] = []
    top_fixes: list[str] = []     # CheckResult ids, most important first
    headline: str = ""            # e.g. "Solid on mobile. Weak on trust."
>>>>>>> Stashed changes
>>>>>>> Stashed changes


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
    progress: list[Step] = []                     # finished milestones, for the live UI
    judgement: UXJudgement | None = None          # AI design review (None = skipped/failed)
    score: AuditScore | None = None
    unlocked: bool = False                        # full report unlocked via the WhatsApp form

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


class UnlockRequest(BaseModel):
    """The WhatsApp gate on the results page. Stored as a lead; the full report unlocks."""
    name: str = Field(min_length=1, max_length=80)
    whatsapp: str = Field(min_length=10, max_length=20, examples=["9876543210"])
    business_name: str | None = Field(default=None, max_length=120)

    @field_validator("whatsapp")
    @classmethod
    def indian_mobile(cls, v: str) -> str:
        """'+91 98765 43210', '098765-43210', '9876543210' -> '919876543210'."""
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if not re.fullmatch(r"[6-9]\d{9}", digits):
            raise ValueError("Enter a 10-digit Indian mobile number")
        return "91" + digits

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Enter your name")
        return v.strip()

    @field_validator("business_name")
    @classmethod
    def blank_is_none(cls, v: str | None) -> str | None:
        return (v or "").strip() or None
