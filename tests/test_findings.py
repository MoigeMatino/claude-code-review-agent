import copy

import pytest

from review_agent.findings import MAX_FIX_LINES, MAX_STRENGTHS, InvalidReview, Review, parse_review
from tests.fakes import GOOD_REVIEW


def test_parses_and_sorts_most_severe_first():
    review = parse_review(GOOD_REVIEW)
    assert review.summary.startswith("One real bug")
    assert [f.severity for f in review.findings] == ["high", "low"]


def test_sorts_low_before_high_input_into_order():
    data = copy.deepcopy(GOOD_REVIEW)
    data["findings"].reverse()
    findings = parse_review(data).findings
    assert findings[0].title == "Discount applied twice"


def test_no_findings_is_a_valid_review():
    assert parse_review({"summary": "Sound.", "strengths": [], "findings": []}) == Review(
        "Sound.", [], []
    )


def test_keeps_impact_and_strengths():
    review = parse_review(GOOD_REVIEW)
    assert review.findings[0].impact == "Customers get the discount twice and pay too little."
    assert review.strengths == GOOD_REVIEW["strengths"]


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.update(findings="none"), "findings list"),
        (lambda d: d["findings"][0].pop("line"), "has no 'line'"),
        (lambda d: d["findings"][0].pop("impact"), "has no 'impact'"),
        (lambda d: d.pop("strengths"), "strengths list"),
        (lambda d: d.update(strengths="good code"), "strengths list"),
        (lambda d: d.update(strengths=[""]), "strengths list"),
        (lambda d: d.update(strengths=[3]), "strengths list"),
        (lambda d: d.update(strengths=["ok"] * (MAX_STRENGTHS + 1)), "at most 3"),
        (lambda d: d["findings"][0].update(severity="urgent"), "unknown severity"),
        (lambda d: d["findings"][0].update(category="style"), "unknown category"),
        (lambda d: d["findings"][0].update(confidence="sure"), "unknown confidence"),
        (lambda d: d["findings"][0].update(line="42"), "whole number"),
        (lambda d: d["findings"][0].update(line=True), "whole number"),
        (lambda d: d["findings"][0].update(line=-1), "whole number"),
    ],
)
def test_rejects_answers_that_break_the_schema(change, message):
    data = copy.deepcopy(GOOD_REVIEW)
    change(data)
    with pytest.raises(InvalidReview, match=message):
        parse_review(data)


def test_rejects_a_non_object():
    with pytest.raises(InvalidReview):
        parse_review(None)


# --- The fix as code (#36) ---


def with_fix(code, lines, index=0):
    data = copy.deepcopy(GOOD_REVIEW)
    data["findings"][index].update(fix_code=code, fix_lines=lines)
    return data


def test_keeps_a_fix_given_as_code():
    review = parse_review(with_fix("    return total\n", 2))
    first = next(f for f in review.findings if f.line == 42)
    assert (first.fix_code, first.fix_lines) == ("    return total\n", 2)


def test_no_fix_as_code_is_valid():
    review = parse_review(GOOD_REVIEW)
    assert all(f.fix_code == "" and f.fix_lines == 0 for f in review.findings)


@pytest.mark.parametrize("missing", ["fix_code", "fix_lines"])
def test_an_answer_without_the_fix_fields_is_refused(missing):
    data = copy.deepcopy(GOOD_REVIEW)
    del data["findings"][0][missing]
    with pytest.raises(InvalidReview, match=f"has no '{missing}'"):
        parse_review(data)


@pytest.mark.parametrize(
    "code, lines, message",
    [
        ("x = 1", 0, "go together"),  # code, but no lines to replace
        ("", 1, "go together"),  # lines to replace, but no code
        ("   \n", 1, "go together"),  # whitespace is no code
        ("x = 1", MAX_FIX_LINES + 1, "from 0 to"),
        ("x = 1", -1, "from 0 to"),
        ("x = 1", True, "from 0 to"),
        (None, 0, "must be text"),
    ],
)
def test_a_fix_that_doesnt_add_up_is_refused(code, lines, message):
    with pytest.raises(InvalidReview, match=message):
        parse_review(with_fix(code, lines))
