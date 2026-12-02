"""
<<<<<<< Updated upstream
=======
<<<<<<< Updated upstream
>>>>>>> Stashed changes
LESSON: Test LLM code WITHOUT calling the LLM.
The judge takes a `post` function. Tests pass a fake that returns canned replies,
so we can check every path — clean answer, messy answer, host that rejects
json_schema, model that never complies — offline, free, and deterministic.
"""

import asyncio
import json
import tempfile

import pytest
from PIL import Image

from app.ai.judge import JudgeError, judge_screenshots, judgement_to_checks
from app.models import Category, Status
from app.scoring import score_audit

GOOD = {
    "business_guess": "Water purifier sales and service in Guntur",
    "offer_clarity": {"score": 4, "reason": "Headline says what they sell.", "evidence": "Hero: 'RO purifiers'"},
    "cta_clarity": {"score": 2, "reason": "No button above the fold.", "evidence": "Only a logo and image"},
    "trust_feel": {"score": 3, "reason": "Real photos but no reviews.", "evidence": "Team photo"},
    "design_freshness": {"score": 3, "reason": "Clean but generic template.", "evidence": "Stock layout"},
    "mobile_experience": {"score": 5, "reason": "Large text, easy to tap.", "evidence": "Mobile hero"},
    "biggest_visual_issue": "No visible way to contact them without scrolling.",
}


def screenshot() -> str:
    f = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    Image.new("RGB", (1440, 900), "white").save(f.name)
    return f.name


def reply(text: str, tokens=(1000, 200)) -> dict:
    return {"choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]}}


class FakeModel:
    """Returns queued replies in order and records every payload it received."""
    def __init__(self, *replies):
        self.replies, self.payloads = list(replies), []

    async def __call__(self, payload):
        self.payloads.append(json.loads(json.dumps(payload)))  # deep copy
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def run(fake):
    return asyncio.run(judge_screenshots(screenshot(), screenshot(), [], "Test", post=fake))


def test_clean_reply():
    fake = FakeModel(reply(json.dumps(GOOD)))
    j, usage = run(fake)
    assert j.cta_clarity.score == 2
    assert usage["calls"] == 1 and usage["prompt_tokens"] == 1000
    sent = fake.payloads[0]
    assert sent["temperature"] == 0
    assert sent["response_format"]["type"] == "json_schema"
    images = [c for c in sent["messages"][1]["content"] if c["type"] == "image_url"]
    assert len(images) == 2 and images[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_markdown_fenced_reply_is_extracted():
    fake = FakeModel(reply("Sure! ```json\n" + json.dumps(GOOD) + "\n```"))
    j, usage = run(fake)
    assert j.offer_clarity.score == 4 and usage["calls"] == 1


def test_invalid_then_repaired():
    bad = dict(GOOD, cta_clarity={"score": 9, "reason": "x", "evidence": "y"})  # score out of 1-5
    fake = FakeModel(reply(json.dumps(bad)), reply(json.dumps(GOOD)))
    j, usage = run(fake)
    assert usage["calls"] == 2 and usage["prompt_tokens"] == 2000
    repair_msg = fake.payloads[1]["messages"][-1]["content"]
    assert "invalid" in repair_msg  # the model was shown its error


def test_host_without_json_schema_falls_back():
    fake = FakeModel(JudgeError("unsupported response_format", status=400), reply(json.dumps(GOOD)))
    run(fake)
    assert fake.payloads[1]["response_format"] == {"type": "json_object"}


def test_never_valid_raises():
    fake = FakeModel(reply("I cannot help"), reply("still no json"))
    with pytest.raises(JudgeError):
        run(fake)


def test_auth_error_is_not_retried():
    fake = FakeModel(JudgeError("LLM HTTP 401: bad key", status=401))
    with pytest.raises(JudgeError):
        run(fake)
    assert len(fake.payloads) == 1


def test_judgement_becomes_scored_design_checks():
    from app.ai.judge import UXJudgement
    checks = judgement_to_checks(UXJudgement.model_validate(GOOD))
    v = {c.id: c.status for c in checks}
    assert v == {
        "design.offer_clarity": Status.PASS,      # 4
        "design.cta_clarity": Status.FAIL,        # 2
        "design.trust_feel": Status.WARN,         # 3
        "design.mobile_experience": Status.PASS,  # 5
        "design.freshness": Status.WARN,          # 3
    }
    assert all(c.category == Category.DESIGN for c in checks)
    # weights 3,3,2,2,1 -> (3 + 0 + 1 + 2 + 0.5) / 11 = 59
    assert score_audit(checks).categories["design"].score == 59
<<<<<<< Updated upstream
=======
=======
LESSON: test the LLM step WITHOUT calling the LLM.
We fake the client and its response. That checks everything we own — the request
we build, how we parse the answer, how a bad answer degrades — for free, offline,
in milliseconds. Whether Claude's *judgement* is good is a different question,
answered by evals on real sites (Day 6), not unit tests.
"""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.judge import (CRITERIA, TOOL_NAME, JudgeError, JudgeSkipped, design_checks,
                       judge_design, parse_response, tool_schema)
from app.models import Category, PageSnapshot, Status, UXJudgement

FIX = Path(__file__).parent / "fixtures"

GOOD_ANSWER = {
    "business_summary": "Water purifier sales and service",
    "biggest_visual_issue": "No visible way to contact them without scrolling",
    "cta_clarity": {"score": 2, "reason": "The only buttons say 'Enter Water World'",
                    "fix": "Put one bold 'WhatsApp us' button in the first screen."},
    "offer_clarity": {"score": 4, "reason": "Headline says water purifiers and solar"},
    "design_freshness": {"score": 3, "reason": "Clean but template-like",
                         "fix": "Use real photos of your team and work."},
    "trust_feel": {"score": 3, "reason": "No reviews or photos of real work",
                   "fix": "Add Google reviews near the top."},
}


def tool_response(answer):
    return SimpleNamespace(content=[
        SimpleNamespace(type="text", text="Here is my review."),
        SimpleNamespace(type="tool_use", name=TOOL_NAME, input=answer),
    ])


class FakeClient:
    """Mimics anthropic.AsyncAnthropic().messages.create and records the call."""

    def __init__(self, response):
        self.response, self.calls = response, []
        self.messages = self

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def snap(tmp_path, with_shots=True) -> PageSnapshot:
    paths = {}
    if with_shots:
        for kind in ("desktop", "mobile"):
            p = tmp_path / f"{kind}.png"
            p.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            paths[f"{kind}_screenshot"] = str(p)
    return PageSnapshot(requested_url="https://example.in/", final_url="https://example.in/",
                        status_code=200, html=(FIX / "good_site.html").read_text(), load_ms=900, **paths)


def test_schema_is_flat_and_has_no_model_field():
    s = tool_schema()
    assert "$defs" not in s and "$ref" not in str(s)
    assert "model" not in s["properties"]
    assert s["properties"]["cta_clarity"]["properties"]["score"]["maximum"] == 5


def test_judge_sends_both_screenshots_and_forces_the_tool(tmp_path):
    client = FakeClient(tool_response(GOOD_ANSWER))
    j = asyncio.run(judge_design(snap(tmp_path), client=client))
    assert j.business_summary == "Water purifier sales and service"
    call = client.calls[0]
    assert call["tool_choice"] == {"type": "tool", "name": TOOL_NAME}
    blocks = call["messages"][0]["content"]
    assert sum(b["type"] == "image" for b in blocks) == 2
    assert "Main heading (H1)" in blocks[-1]["text"]


def test_no_screenshots_skips(tmp_path):
    with pytest.raises(JudgeSkipped):
        asyncio.run(judge_design(snap(tmp_path, with_shots=False), client=FakeClient(None)))


def test_bad_answers_raise_judge_error():
    with pytest.raises(JudgeError):  # score 9 breaks ge=1, le=5
        parse_response(tool_response({**GOOD_ANSWER, "cta_clarity": {"score": 9, "reason": "x"}}), "m")
    with pytest.raises(JudgeError):  # model answered in text instead of the tool
        parse_response(SimpleNamespace(content=[SimpleNamespace(type="text", text="hi")]), "m")


def test_design_checks_map_scores_to_statuses():
    j = UXJudgement.model_validate(GOOD_ANSWER)
    checks = {c.id: c for c in design_checks(j)}
    assert checks["design.cta"].status == Status.FAIL          # 2/5
    assert checks["design.offer"].status == Status.PASS        # 4/5
    assert checks["design.offer"].fix is None
    assert checks["design.freshness"].status == Status.WARN    # 3/5
    assert "(AI 2/5)" in checks["design.cta"].detail
    assert all(c.category == Category.DESIGN for c in checks.values())


def test_missing_review_still_returns_four_info_rows():
    checks = design_checks(None, "skipped")
    assert len(checks) == len(CRITERIA)
    assert all(c.status == Status.INFO for c in checks)
>>>>>>> Stashed changes
>>>>>>> Stashed changes
