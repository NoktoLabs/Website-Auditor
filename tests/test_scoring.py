<<<<<<< Updated upstream
=======
<<<<<<< Updated upstream
>>>>>>> Stashed changes
"""Scoring rules, pinned down. If you change a weight on purpose, update these numbers."""

from app.models import Category, CheckResult, Status
from app.scoring import grade, score_audit, top_issues

C, S = Category, Status


def chk(id, cat, status, weight=1):
    return CheckResult(id=id, category=cat, title=id, status=status, detail="", weight=weight)


def test_all_pass_is_100():
    checks = [chk(f"{c.value}.x", c, S.PASS, 3) for c in Category]
    sc = score_audit(checks)
    assert sc.overall == 100 and sc.grade == "Excellent" and sc.missing == []


def test_points_and_weights_within_category():
    # SEO: weight-3 PASS (3) + weight-1 FAIL (0) + weight-2 WARN (1) = 4 / 6 = 67
    checks = [chk("a", C.SEO, S.PASS, 3), chk("b", C.SEO, S.FAIL, 1), chk("c", C.SEO, S.WARN, 2)]
    assert score_audit(checks).categories["seo"].score == 67


def test_info_is_ignored_not_failed():
    checks = [chk("a", C.SEO, S.PASS, 3), chk("b", C.SEO, S.INFO, 3)]
    assert score_audit(checks).categories["seo"].score == 100


def test_missing_category_renormalises():
    # Only SEO (100) and Trust (0) have data: (100*15 + 0*25) / 40 = 37.5 -> 38
    checks = [chk("a", C.SEO, S.PASS, 3), chk("b", C.TRUST, S.FAIL, 3),
              chk("p", C.PERFORMANCE, S.INFO, 3)]
    sc = score_audit(checks)
    assert sc.overall == 38
    assert set(sc.missing) == {"performance", "mobile", "tech", "design"}


def test_weight_zero_never_scored():
    checks = [chk("tech.platform", C.TECH, S.FAIL, 0), chk("t", C.TECH, S.PASS, 3)]
    assert score_audit(checks).categories["tech"].score == 100


def test_top_issues_rank_by_impact():
    checks = [
        chk("seo.lang", C.SEO, S.WARN, 1),          # 0.5*1*15 = 7.5
        chk("trust.whatsapp", C.TRUST, S.FAIL, 2),  # 1.0*2*25 = 50
        chk("tech.console", C.TECH, S.WARN, 1),     # 0.5*1*10 = 5
        chk("perf.lcp", C.PERFORMANCE, S.FAIL, 3),  # 1.0*3*20 = 60
        chk("seo.ok", C.SEO, S.PASS, 3),
    ]
    assert top_issues(checks) == ["perf.lcp", "trust.whatsapp", "seo.lang", "tech.console"]


def test_grade_bands():
    assert [grade(x) for x in (95, 90, 80, 60, 10)] == ["Excellent", "Excellent", "Good", "Needs work", "Poor"]


def test_thin_evidence_category_is_missing_not_100():
    """Regression: PageSpeed skipped -> Performance had only image_formats (weight 1)."""
    checks = [chk("perf.image_formats", C.PERFORMANCE, S.PASS, 1), chk("a", C.SEO, S.WARN, 3)]
    sc = score_audit(checks)
    assert "performance" in sc.missing
    assert "performance" not in sc.categories
    assert sc.overall == 50
<<<<<<< Updated upstream
=======
=======
"""
LESSON: scoring is pure arithmetic, so test it like arithmetic: tiny hand-built
inputs, exact expected outputs. If someone changes a weight, these tell you
exactly which promises to customers just changed.
"""

from app.models import Category, CheckResult, Status
from app.scoring import grade, headline, score_audit, score_category, top_fixes

P, W, F, I = Status.PASS, Status.WARN, Status.FAIL, Status.INFO


def c(id, cat, status, weight=1, fix="do it"):
    return CheckResult(id=id, category=cat, title=id, status=status, detail="x",
                       fix=None if status == P else fix, weight=weight)


def test_grade_bands():
    assert [grade(s) for s in (100, 90, 89, 75, 74, 50, 49, 0)] == [
        "Excellent", "Excellent", "Good", "Good", "Needs work", "Needs work", "Poor", "Poor"]
    assert grade(None) is None


def test_category_score_is_weighted():
    checks = [c("a", Category.TRUST, P, 3), c("b", Category.TRUST, F, 2), c("d", Category.TRUST, W, 1)]
    s = score_category(Category.TRUST, checks)
    # (3*1 + 2*0 + 1*0.5) / 6 = 58.3
    assert s.score == 58 and s.grade == "Needs work"
    assert (s.passed, s.warned, s.failed, s.total) == (1, 1, 1, 3)


def test_info_and_weight_zero_are_ignored():
    checks = [c("a", Category.TECH, P, 2), c("p", Category.TECH, I, 0), c("e", Category.TECH, I, 1)]
    # info counts as "not measured": 2 of 3 weight measured -> scored on what we know
    assert score_category(Category.TECH, checks).score == 100


def test_category_with_too_little_data_is_missing():
    # PageSpeed down: only the HTML image check ran -> 1 of 9 weight measured.
    checks = [c("perf.lcp", Category.PERFORMANCE, I, 3), c("perf.cls", Category.PERFORMANCE, I, 2),
              c("perf.tbt", Category.PERFORMANCE, I, 2), c("perf.w", Category.PERFORMANCE, I, 1),
              c("perf.img", Category.PERFORMANCE, F, 1),
              c("trust.https", Category.TRUST, P, 3)]
    result = score_audit(checks)
    perf = next(x for x in result.categories if x.category == Category.PERFORMANCE)
    assert perf.score is None and perf.grade is None
    assert result.partial and result.missing == [Category.PERFORMANCE]
    assert result.overall == 100  # only trust could be scored


def test_overall_is_category_weighted():
    checks = [c("t", Category.TRUST, P, 1), c("x", Category.TECH, F, 1)]
    # trust 100 (weight 25), tech 0 (weight 5) -> 2500 / 30 = 83
    assert score_audit(checks).overall == 83


def test_top_fixes_prefer_fails_heavy_and_spread_categories():
    checks = [
        c("seo.a", Category.SEO, F, 3), c("seo.b", Category.SEO, F, 3),
        c("trust.https", Category.TRUST, F, 3), c("design.cta", Category.DESIGN, F, 3),
        c("trust.social", Category.TRUST, W, 1), c("tech.js", Category.TECH, F, 1),
        c("trust.ok", Category.TRUST, P, 3),
    ]
    # all weight-3 fails first; trust beats design beats seo; only one seo on the first pass
    assert top_fixes(checks) == ["trust.https", "design.cta", "seo.a"]


def test_top_fixes_fill_up_from_same_category():
    checks = [c("seo.a", Category.SEO, F, 2), c("seo.b", Category.SEO, W, 2), c("seo.c", Category.SEO, W, 1)]
    assert top_fixes(checks) == ["seo.a", "seo.b", "seo.c"]


def test_headlines():
    def cats(**scores):
        return score_audit([c(f"{k}.x", Category(k), P if v else F) for k, v in scores.items()]).categories

    assert headline(cats(trust=True, seo=True)) == "Your website is in great shape."
    assert headline(cats(trust=False, seo=False)) == "Your website is losing you customers."
    assert headline(cats(mobile=True, trust=False)) == "Solid on phones. Weak on trust."
    assert headline([]) == "Here's what we found."
>>>>>>> Stashed changes
>>>>>>> Stashed changes
