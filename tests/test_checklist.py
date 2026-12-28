"""The review as a Markdown checklist: the page's groups, your answers, and honesty about stops."""

import dataclasses

from review_agent.agent import ReviewResult
from review_agent.checklist import GROUPS, to_markdown
from review_agent.findings import Finding


def note(title, severity, line=1, fix_code="", fix_lines=0):
    return Finding(
        title,
        severity,
        "correctness",
        "shop/cart.py",
        line,
        f"{title}: impact",
        "why",
        f"{title}: fix",
        "high",
        fix_code,
        fix_lines,
    )


RESULT = ReviewResult(
    status="ok",
    summary="Two things first.",
    strengths=["Money in cents."],
    findings=[
        note("Low one", "low"),
        note("Critical one", "critical", 9),
        note("Medium one", "medium"),
    ],
    model="claude-sonnet-5-6",
    cost_usd=0.0123,
    duration_ms=8400,
)


def md(result=RESULT, **kw):
    return to_markdown(result, **({"folder": "/code/shop"} | kw))


def test_groups_cover_every_severity_once():
    severities = [s for g in GROUPS for s in g["severities"]]
    assert sorted(severities) == ["critical", "high", "low", "medium"]


def test_it_follows_the_pages_order_and_signs_itself():
    text = md(
        branch={"branch": "coupons", "base": "main", "count": 2},
        cap_usd=0.5,
        when="2026-12-28T10:00:00+00:00",
    )
    assert text.startswith(
        "## Review of `coupons` → `main`\n\n"
        "claude-sonnet-5-6 · 8 s · $0.01 of a $0.50 cap · 2026-12-28"
    )
    order = [
        text.index(t)
        for t in (
            "Before your pull request",
            "Critical one",
            "Worth fixing",
            "Medium one",
            "When you have time",
            "Low one",
            "What was done well",
        )
    ]
    assert order == sorted(order)
    assert "- [ ] **Critical one** (`shop/cart.py:9`)" in text
    assert "  Fix: Critical one: fix" in text


def test_your_answers_show():
    text = md(answers={0: "nope", 2: "later"})
    assert "**Medium one** (`shop/cart.py:1`) *(left for later)*" in text
    assert "When you have time" not in text  # its only note was set aside
    assert "### Set aside as not a problem\n\n- Low one (`shop/cart.py:1`)" in text


def test_a_fix_given_as_code_is_included():
    findings = [note("Coupon", "high", 22, "    if today <= coupon.expires_on:", 1)]
    text = md(dataclasses.replace(RESULT, findings=findings))
    assert "  ```\n      if today <= coupon.expires_on:\n  ```" in text


def test_nothing_found_says_ready():
    assert "Nothing to fix. Ready for your pull request." in md(
        dataclasses.replace(RESULT, findings=[])
    )


def test_a_stopped_review_never_looks_clean():
    stopped = ReviewResult(status="over_budget", model="m", cost_usd=0.5)
    text = md(stopped, cap_usd=0.5)
    assert "**This review didn't finish.** It stopped at the $0.50 cap before finishing." in text
    assert "not a clean result" in text
    assert "- [ ]" not in text and "Nothing to fix" not in text


def test_a_folder_review_names_the_folder_not_your_home():
    text = md(folder="/home/someone/code/shop")
    assert text.startswith("## Review of `shop`")
    assert "/home/someone" not in text
