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
