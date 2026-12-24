import copy

import pytest

from review_agent.findings import InvalidReview, parse_review
from tests.fakes import GOOD_REVIEW


def test_parses_and_sorts_most_severe_first():
    summary, findings = parse_review(GOOD_REVIEW)
    assert summary.startswith("One real bug")
    assert [f.severity for f in findings] == ["high", "low"]


def test_sorts_low_before_high_input_into_order():
    data = copy.deepcopy(GOOD_REVIEW)
    data["findings"].reverse()
    _, findings = parse_review(data)
    assert findings[0].title == "Discount applied twice"


def test_no_findings_is_a_valid_review():
    assert parse_review({"summary": "Sound.", "findings": []}) == ("Sound.", [])


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.update(findings="none"), "findings list"),
        (lambda d: d["findings"][0].pop("line"), "has no 'line'"),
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
