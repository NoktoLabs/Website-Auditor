"""
<<<<<<< Updated upstream
=======
<<<<<<< Updated upstream
>>>>>>> Stashed changes
scoring.py — turn 32 check results into one number a business owner understands.

LESSON 1: Scores are a PRODUCT decision, not a math fact.
  "Your site scores 47/100" is what makes a lead reply on WhatsApp. But the number
  is only as honest as its rules, so every rule here is explicit and tested:
    - each check earns points:  PASS = 1.0   WARN = 0.5   FAIL = 0.0
    - INFO checks (skipped / neutral) are left out entirely — missing data must
      not count as failure, or a PageSpeed timeout would tank every score
    - a check's `weight` (1-3) says how much it matters inside its category
    - categories are then blended with CATEGORY_WEIGHTS into the overall score

LESSON 2: Re-normalise when data is missing.
  If PageSpeed failed, the Performance category may have only 1 scored check. If it
  has none, we drop the category and spread its weight over the others, instead of
  silently scoring it 0. We also report `missing` so the UI can say "partial score".

LESSON 3: Keep it a pure function.
  score(checks) -> AuditScore. No I/O. Same input, same output, every time —
  which is exactly what lets us test it and lets the LLM report quote it.
<<<<<<< Updated upstream
=======
=======
scoring.py — turn ~35 check results into the numbers a business owner sees.

LESSON 1: Scoring is a product decision written as arithmetic.
  pass = 1 point, warn = half, fail = 0, each multiplied by the check's weight (1-3).
  info = "not measured / just a fact" and counts for nothing either way.
  Category score = points earned / points possible x 100.
  Overall = weighted average of the categories (trust and SEO matter more to a
  local business than tech hygiene). Every weight is a constant below, so the
  "why is my score 71?" conversation has an exact answer.

LESSON 2: Don't fake precision.
  If PageSpeed timed out, performance has 1 of 5 checks measured. Scoring it on that
  one check would be a lie, so a category needs at least half its weight measured,
  otherwise it's "no data" and the overall score is flagged partial.

LESSON 3: Pure functions.
  No I/O here at all. Feed it CheckResults, get an AuditScore. Tested in milliseconds.
>>>>>>> Stashed changes
>>>>>>> Stashed changes
"""

from __future__ import annotations

from app.models import AuditScore, Category, CategoryScore, CheckResult, Status

POINTS = {Status.PASS: 1.0, Status.WARN: 0.5, Status.FAIL: 0.0}

<<<<<<< Updated upstream
=======
<<<<<<< Updated upstream
>>>>>>> Stashed changes
# How much each category counts in the overall score (sums to 100).
# Trust is weighted as high as performance on purpose: for a local Indian business,
# "can I call / WhatsApp / believe them?" loses more customers than a slow paint.
CATEGORY_WEIGHTS: dict[Category, int] = {
    Category.PERFORMANCE: 20,
    Category.TRUST: 25,
    Category.SEO: 15,
    Category.MOBILE: 15,
    Category.DESIGN: 15,   # vision LLM; marked missing (partial score) when the AI is off
    Category.TECH: 10,
}

# EVAL FIX (found on the first scored run): with PageSpeed skipped, Performance was
# scored on ONE weight-1 check (image formats) and showed 100, inflating a gateway
# site to "81 Good". A category needs at least this much scored weight to count;
# below it we treat the category as missing and label the score partial.
MIN_SCORED_WEIGHT = 3

GRADES = [(90, "Excellent"), (75, "Good"), (50, "Needs work"), (0, "Poor")]


def grade(score: int) -> str:
    return next(label for floor, label in GRADES if score >= floor)


def score_audit(checks: list[CheckResult]) -> AuditScore:
    categories: dict[str, CategoryScore] = {}
    missing: list[str] = []

    for cat in CATEGORY_WEIGHTS:
        scored = [c for c in checks if c.category == cat and c.status in POINTS and c.weight > 0]
        if sum(c.weight for c in scored) < MIN_SCORED_WEIGHT:
            missing.append(cat.value)
            continue
        earned = sum(POINTS[c.status] * c.weight for c in scored)
        possible = sum(c.weight for c in scored)
        s = round(100 * earned / possible)
        categories[cat.value] = CategoryScore(
            score=s, grade=grade(s), checks_scored=len(scored),
            fails=sum(c.status == Status.FAIL for c in scored),
            warns=sum(c.status == Status.WARN for c in scored),
        )

    # Blend categories, re-normalising over the ones we could actually score.
    total_weight = sum(CATEGORY_WEIGHTS[Category(k)] for k in categories)
    overall = round(
        sum(cs.score * CATEGORY_WEIGHTS[Category(k)] for k, cs in categories.items()) / total_weight
    ) if total_weight else 0
<<<<<<< Updated upstream
=======
=======
# How much each category counts towards the overall score (re-normalised over the
# categories we could actually score).
CATEGORY_WEIGHTS = {
    Category.TRUST: 25,
    Category.SEO: 20,
    Category.MOBILE: 20,
    Category.PERFORMANCE: 15,
    Category.DESIGN: 15,
    Category.TECH: 5,
}

# Display order on the results page.
DISPLAY_ORDER = [Category.TRUST, Category.SEO, Category.MOBILE, Category.DESIGN,
                 Category.TECH, Category.PERFORMANCE]

# Tie-breaker for "top 3 fixes": what costs a local business the most customers.
FIX_PRIORITY = [Category.TRUST, Category.DESIGN, Category.SEO, Category.MOBILE,
                Category.PERFORMANCE, Category.TECH]

MIN_COVERAGE = 0.5  # share of a category's weight that must be measured to score it

# Used in the headline: "Solid on <strong>. Weak on <weak>."
ON_LABEL = {Category.TRUST: "trust", Category.SEO: "Google", Category.MOBILE: "phones",
            Category.DESIGN: "design", Category.TECH: "the basics", Category.PERFORMANCE: "speed"}
NOUN_LABEL = {Category.TRUST: "Trust", Category.SEO: "Google visibility", Category.MOBILE: "Mobile",
              Category.DESIGN: "Design", Category.TECH: "The basics", Category.PERFORMANCE: "Speed"}


def grade(score: int | None) -> str | None:
    if score is None:
        return None
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Needs work"
    return "Poor"


def score_category(category: Category, checks: list[CheckResult]) -> CategoryScore:
    mine = [c for c in checks if c.category == category]
    scored = [c for c in mine if c.weight > 0 and c.status in POINTS]
    possible_weight = sum(c.weight for c in mine if c.weight > 0)
    measured_weight = sum(c.weight for c in scored)

    score = None
    if measured_weight and measured_weight >= MIN_COVERAGE * possible_weight:
        earned = sum(POINTS[c.status] * c.weight for c in scored)
        score = round(100 * earned / measured_weight)

    return CategoryScore(
        category=category,
        score=score,
        grade=grade(score),
        passed=sum(c.status == Status.PASS for c in mine),
        warned=sum(c.status == Status.WARN for c in mine),
        failed=sum(c.status == Status.FAIL for c in mine),
        total=len(mine),
    )


def top_fixes(checks: list[CheckResult], n: int = 3) -> list[str]:
    """Fails before warnings, heavy checks first, and at most one per category
    on the first pass so the top 3 aren't all 'SEO'."""
    candidates = [c for c in checks if c.weight > 0 and c.status in (Status.FAIL, Status.WARN) and c.fix]
    candidates.sort(key=lambda c: (c.status != Status.FAIL, -c.weight, FIX_PRIORITY.index(c.category)))

    picked: list[CheckResult] = []
    seen: set[Category] = set()
    for c in candidates:                      # pass 1: one per category
        if c.category not in seen:
            picked.append(c)
            seen.add(c.category)
        if len(picked) == n:
            break
    for c in candidates:                      # pass 2: fill up if needed
        if len(picked) == n:
            break
        if c not in picked:
            picked.append(c)

    picked.sort(key=lambda c: candidates.index(c))  # keep importance order
    return [c.id for c in picked[:n]]


def headline(categories: list[CategoryScore]) -> str:
    scored = [c for c in categories if c.score is not None]
    if not scored:
        return "Here's what we found."
    best = max(scored, key=lambda c: c.score)   # max/min keep the first on ties,
    worst = min(scored, key=lambda c: c.score)  # i.e. DISPLAY_ORDER decides
    if worst.score >= 90:
        return "Your website is in great shape."
    if best.score < 50:
        return "Your website is losing you customers."
    if worst.score >= 75:
        return "Good site. A few quick wins left."
    if best.score >= 75:
        return f"Solid on {ON_LABEL[best.category]}. Weak on {ON_LABEL[worst.category]}."
    return f"Decent start. {NOUN_LABEL[worst.category]} needs work."


def score_audit(checks: list[CheckResult]) -> AuditScore:
    categories = [score_category(cat, checks) for cat in DISPLAY_ORDER]
    scored = [c for c in categories if c.score is not None]
    missing = [c.category for c in categories if c.score is None and c.total > 0]

    overall = None
    if scored:
        total_weight = sum(CATEGORY_WEIGHTS[c.category] for c in scored)
        overall = round(sum(c.score * CATEGORY_WEIGHTS[c.category] for c in scored) / total_weight)
>>>>>>> Stashed changes
>>>>>>> Stashed changes

    return AuditScore(
        overall=overall,
        grade=grade(overall),
<<<<<<< Updated upstream
=======
<<<<<<< Updated upstream
>>>>>>> Stashed changes
        categories=categories,
        top_issues=top_issues(checks),
        missing=missing,
    )


def impact(c: CheckResult) -> float:
    """How much fixing this check would raise the overall score, roughly.
    Used to rank problems so the report leads with the biggest wins."""
    lost = 1.0 - POINTS.get(c.status, 1.0)
    return lost * c.weight * CATEGORY_WEIGHTS.get(c.category, 0)


def top_issues(checks: list[CheckResult], n: int = 5) -> list[str]:
    problems = [c for c in checks if c.status in (Status.FAIL, Status.WARN) and c.weight > 0]
    problems.sort(key=lambda c: (-impact(c), c.id))  # id as tie-break = stable order
    return [c.id for c in problems[:n]]
<<<<<<< Updated upstream
=======
=======
        partial=bool(missing),
        missing=missing,
        categories=categories,
        top_fixes=top_fixes(checks),
        headline=headline(categories),
    )
>>>>>>> Stashed changes
>>>>>>> Stashed changes
