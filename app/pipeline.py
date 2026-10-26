"""
pipeline.py — the conductor. Runs every stage in the right order and handles failure.

    URL ─┬─> fetch_page (Playwright)  ─┐
         └─> fetch_both (PageSpeed)   ─┴─> run_all_checks ─> score_audit ─> Audit
               (these two run AT THE SAME TIME)

LESSON 1: Concurrency is the cheapest speed-up.
  Playwright takes ~10s, PSI takes ~30s. Run them in sequence = 40s.
  Run them together with asyncio.gather = ~30s. One line of code.

LESSON 2: Graceful degradation.
  If PSI times out, we still have 25+ checks from the browser — return those
  and record a warning. Only if the PAGE ITSELF won't load do we fail the audit.
  A partial report a lead receives > an error message they receive.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone

from app.checks import PageContext, run_all_checks
from app.fetch import FetchError, fetch_page
from app.models import Audit, AuditState, PageSnapshot
from app.pagespeed import fetch_both
from app.scoring import score_audit


def new_audit_id() -> str:
    return uuid.uuid4().hex[:12]


async def run_audit(url: str, audit_id: str | None = None, use_pagespeed: bool = True) -> Audit:
    audit = Audit(id=audit_id or new_audit_id(), url=url, state=AuditState.RUNNING)
    start = time.perf_counter()

    async def no_psi():
        return {}

    snap_result, psi_result = await asyncio.gather(
        fetch_page(url, audit.id),
        fetch_both(url) if use_pagespeed else no_psi(),
        return_exceptions=True,  # don't let one failure cancel the other
    )

    # --- the page itself must load, otherwise there's nothing to audit ---
    if isinstance(snap_result, BaseException):
        audit.state = AuditState.FAILED
        audit.error = str(snap_result) if isinstance(snap_result, FetchError) else (
            f"Unexpected error while loading the page: {type(snap_result).__name__}: {snap_result}"
        )
        return _finish(audit, start)
    snapshot: PageSnapshot = snap_result

    # --- PageSpeed is optional: keep what worked, warn about what didn't ---
    if isinstance(psi_result, BaseException):
        audit.warnings.append(f"PageSpeed unavailable: {psi_result}")
    else:
        for strategy, res in psi_result.items():
            if isinstance(res, BaseException):
                audit.warnings.append(f"PageSpeed {strategy} failed: {res}")
            else:
                audit.pagespeed[strategy] = res

    ctx = PageContext(snapshot=snapshot, pagespeed=audit.pagespeed)
    audit.checks = run_all_checks(ctx)
    audit.score = score_audit(audit.checks)
    audit.final_url = snapshot.final_url
    audit.desktop_screenshot = snapshot.desktop_screenshot
    audit.mobile_screenshot = snapshot.mobile_screenshot
    audit.state = AuditState.DONE
    return _finish(audit, start)


def _finish(audit: Audit, start: float) -> Audit:
    audit.finished_at = datetime.now(timezone.utc)
    audit.duration_ms = int((time.perf_counter() - start) * 1000)
    return audit
