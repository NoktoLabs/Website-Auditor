"""
judge.py — the AI design review. Claude looks at the screenshots and scores what rules can't.

LESSON 1: Use the LLM only for what rules can't do.
  "Is there a WhatsApp link?" is a regex: free, instant, identical every run (checks/).
  "Is there ONE obvious next step in the first screen?" needs eyes. That's the LLM's job.
  So the model gets the two screenshots plus a few facts we already extracted, and
  answers four narrow questions. It never re-checks things our rules already know.

LESSON 2: Structured output via a forced tool call.
  We describe a tool whose input schema IS our Pydantic model (UXJudgement), then set
  tool_choice to force Claude to call it. The "answer" is the tool's input: JSON in
  exactly our shape. We still validate it with Pydantic — trust, but verify.
  No regex-parsing of free text, no "please answer in JSON" begging.

LESSON 3: Narrow rubrics beat open questions.
  "Rate this website" gives mush. "1-5: is there ONE obvious next step in the first
  screen on desktop AND mobile?" gives scores you can compare across sites, which is
  what makes evals (Day 6) possible.

LESSON 4: The LLM is optional.
  No API key, a timeout, or a bad answer -> the audit still finishes, the design
  category is just marked "no data". Same graceful degradation as PageSpeed.
"""

from __future__ import annotations

import base64
import copy
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from app.config import settings
from app.models import Category, CheckResult, PageSnapshot, Status, UXJudgement

TOOL_NAME = "submit_design_review"

SYSTEM_PROMPT = """You are a senior web designer reviewing a small-business website in India \
for its owner. You get two screenshots of the FIRST SCREEN only: desktop (1440px wide) and \
mobile (390px wide), plus a few facts extracted from the HTML.

Rules:
- Judge only what is visible in the screenshots. Do not guess about pages you can't see.
- Be strict but fair. 3 = acceptable, 4 = good, 5 = excellent and rare.
- Write for a busy shop owner: short, concrete, no jargon (no "CTA", "above the fold", "UX").
- Every reason must point at something visible ("the only button says 'Enter Water World'").
- Indian customers strongly prefer WhatsApp and phone calls over contact forms.
- If a screenshot is blank, broken, or a cookie/popup covers the page, say so and score low.
Submit your review with the submit_design_review tool."""

# (check id, UXJudgement field, title shown in the report, weight)
CRITERIA: list[tuple[str, str, str, int]] = [
    ("design.cta", "cta_clarity", "Clear next step in the first screen", 3),
    ("design.offer", "offer_clarity", "Clear offer within 5 seconds", 2),
    ("design.freshness", "design_freshness", "Modern, professional look", 2),
    ("design.trust_feel", "trust_feel", "Looks like a real, trustworthy business", 2),
]


class JudgeSkipped(RuntimeError):
    """The review was intentionally not run (no API key, no screenshots)."""


class JudgeError(RuntimeError):
    """The model was called but we couldn't get a valid review out of it."""


# ---------------------------------------------------------------------------
# Building the request (pure functions, unit-tested without the network)
# ---------------------------------------------------------------------------

def page_facts(snapshot: PageSnapshot, max_chars: int = 1200) -> str:
    """A few facts the model can't reliably read from pixels, as plain text."""
    soup = BeautifulSoup(snapshot.html, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    h1 = soup.find("h1")
    desc = soup.find("meta", attrs={"name": "description"})
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ").split())[:max_chars]
    return (
        f"URL: {snapshot.final_url}\n"
        f"Page title: {title or '(none)'}\n"
        f"Main heading (H1): {h1.get_text(' ', strip=True) if h1 else '(none)'}\n"
        f"Meta description: {(desc.get('content') or '').strip() if desc else '(none)'}\n"
        f"Start of the page text: {text or '(no text found)'}"
    )


def _image_block(path: str) -> dict:
    data = base64.standard_b64encode(Path(path).read_bytes()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}


def build_messages(snapshot: PageSnapshot) -> list[dict]:
    content: list[dict] = []
    if snapshot.desktop_screenshot and Path(snapshot.desktop_screenshot).exists():
        content += [{"type": "text", "text": "Desktop screenshot (first screen):"},
                    _image_block(snapshot.desktop_screenshot)]
    if snapshot.mobile_screenshot and Path(snapshot.mobile_screenshot).exists():
        content += [{"type": "text", "text": "Mobile screenshot (first screen):"},
                    _image_block(snapshot.mobile_screenshot)]
    if not content:
        raise JudgeSkipped("no screenshots to review")
    content.append({"type": "text", "text": "Facts from the HTML:\n" + page_facts(snapshot)})
    return [{"role": "user", "content": content}]


def _inline_refs(schema: dict) -> dict:
    """Pydantic puts nested models in $defs and points at them with $ref.
    Inlining them gives the model one flat, self-contained schema to fill in."""
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                target = copy.deepcopy(defs[node["$ref"].split("/")[-1]])
                extra = {k: v for k, v in node.items() if k != "$ref"}
                return walk({**target, **extra})
            return {k: walk(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)


def tool_schema() -> dict:
    schema = _inline_refs(UXJudgement.model_json_schema())
    schema["properties"].pop("model", None)  # ours, not the model's
    return schema


def review_tool() -> dict:
    return {
        "name": TOOL_NAME,
        "description": "Submit the design review of the website's first screen.",
        "input_schema": tool_schema(),
    }


# ---------------------------------------------------------------------------
# Calling Claude
# ---------------------------------------------------------------------------

def parse_response(response: Any, model: str) -> UXJudgement:
    """Pull the forced tool call out of the response and validate it."""
    for block in getattr(response, "content", []) or []:
        if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == TOOL_NAME:
            try:
                judgement = UXJudgement.model_validate(block.input)
            except Exception as e:  # pydantic ValidationError: the model broke the schema
                raise JudgeError(f"AI review didn't match the schema: {e}") from e
            judgement.model = model
            return judgement
    raise JudgeError("AI review returned no tool call")


async def judge_design(snapshot: PageSnapshot, client: Any = None) -> UXJudgement:
    """Ask Claude to review the screenshots. `client` is injectable for tests."""
    if client is None:
        if not settings.anthropic_api_key:
            raise JudgeSkipped("no ANTHROPIC_API_KEY set")
        from anthropic import AsyncAnthropic  # imported lazily: tests don't need the SDK

        client = AsyncAnthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.judge_timeout_s,
            max_retries=2,  # the SDK retries 429/5xx with backoff for us
        )

    messages = build_messages(snapshot)
    response = await client.messages.create(
        model=settings.anthropic_model,
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        tools=[review_tool()],
        tool_choice={"type": "tool", "name": TOOL_NAME},  # force the structured answer
        messages=messages,
    )
    return parse_response(response, settings.anthropic_model)


# ---------------------------------------------------------------------------
# Turning the review into normal CheckResults
# ---------------------------------------------------------------------------

def _status(score: int) -> Status:
    return Status.PASS if score >= 4 else Status.WARN if score == 3 else Status.FAIL


def design_checks(judgement: UXJudgement | None, why_missing: str = "") -> list[CheckResult]:
    """Same shape as every rule check, so scoring and the UI need no special cases.
    Without a review we still return the 4 rows (as INFO) so the check count is stable."""
    out = []
    for check_id, field, title, weight in CRITERIA:
        if judgement is None:
            out.append(CheckResult(
                id=check_id, category=Category.DESIGN, title=title, weight=weight,
                status=Status.INFO,
                detail=f"AI design review unavailable{f' ({why_missing})' if why_missing else ''}.",
            ))
            continue
        crit = getattr(judgement, field)
        status = _status(crit.score)
        out.append(CheckResult(
            id=check_id, category=Category.DESIGN, title=title, weight=weight,
            status=status, value=crit.score,
            detail=f"{crit.reason.rstrip('.')}. (AI {crit.score}/5)",
            fix=None if status == Status.PASS else crit.fix,
        ))
    return out
