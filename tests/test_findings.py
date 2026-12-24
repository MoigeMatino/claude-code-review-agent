import copy

import pytest

from review_agent.findings import MAX_STRENGTHS, InvalidReview, Review, parse_review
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
