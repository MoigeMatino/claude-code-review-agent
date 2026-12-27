import dataclasses
import json

import pytest

from review_agent.findings import Finding
from review_agent.scoring import (
    LINE_TOLERANCE,
    AnswerKey,
    PlantedBug,
    load_key,
    normalise_path,
    score,
    totals,
)

MEAN = PlantedBug("mean", "metrics", "metrics/report.py", (28, 28), "correctness", "high", "m")
EMPTY = PlantedBug("empty", "metrics", "metrics/report.py", (27, 27), "reliability", "medium", "e")
PCT = PlantedBug("pct", "metrics", "metrics/report.py", (17, 19), "correctness", "medium", "p")
PICKLE = PlantedBug("pickle", "metrics", "metrics/cache.py", (7, 19), "security", "high", "k")
KEY = AnswerKey((MEAN, EMPTY, PCT, PICKLE), ("ratelimit",))


def finding(file, line, category="correctness", title="t"):
    return Finding(title, "medium", category, file, line, "impact", "why", "fix", "high")


def test_an_exact_hit_is_caught_and_labelled_right():
    s = score("metrics", [finding("metrics/cache.py", 19, "security")], KEY)
    assert [m.bug.id for m in s.caught] == ["pickle"]
    assert s.caught[0].category_agrees
    assert {b.id for b in s.missed} == {"mean", "empty", "pct"}


@pytest.mark.parametrize(
    "line, caught",
    [
        (17 - LINE_TOLERANCE, True),
        (19 + LINE_TOLERANCE, True),
        (19 + LINE_TOLERANCE + 1, False),
        (10, False),
    ],
)
def test_the_line_tolerance_is_fixed(line, caught):
    s = score("metrics", [finding("metrics/report.py", line)], KEY)
    assert ("pct" in [m.bug.id for m in s.caught]) is caught


def test_a_different_label_still_catches_the_bug_but_is_reported():
    s = score("metrics", [finding("metrics/cache.py", 10, "reliability")], KEY)
    assert [m.bug.id for m in s.caught] == ["pickle"]
    assert not s.caught[0].category_agrees


def test_the_wrong_file_is_not_a_catch():
    s = score("metrics", [finding("metrics/load.py", 19, "security")], KEY)
    assert s.caught == [] and len(s.unmatched) == 1


def test_neighbouring_bugs_go_to_the_matching_category_first():
    # Line 27 is the empty-log bug, line 28 the mean; both are within tolerance of each.
    s = score("metrics", [finding("metrics/report.py", 27, "correctness")], KEY)
    assert [m.bug.id for m in s.caught] == ["mean"]


def test_two_findings_on_neighbouring_bugs_catch_both():
    s = score(
        "metrics",
        [
            finding("metrics/report.py", 28, "correctness"),
            finding("metrics/report.py", 27, "reliability"),
        ],
        KEY,
    )
    assert sorted(m.bug.id for m in s.caught) == ["empty", "mean"]


def test_one_finding_catches_one_bug_at_most():
    s = score("metrics", [finding("metrics/report.py", 27, "reliability")], KEY)
    assert [m.bug.id for m in s.caught] == ["empty"]
    assert "mean" in [b.id for b in s.missed]


def test_a_repeat_is_a_duplicate_not_a_second_catch_or_a_false_alarm():
    s = score(
        "metrics",
        [finding("metrics/cache.py", 19, "security"), finding("metrics/cache.py", 18, "security")],
        KEY,
    )
    assert len(s.caught) == 1 and len(s.duplicates) == 1 and s.unmatched == []


def test_unmatched_findings_wait_for_triage():
    s = score("metrics", [finding("metrics/job.py", 5)], KEY)
    assert len(s.unmatched) == 1 and s.false_alarms == []


def test_every_finding_on_the_clean_codebase_is_a_false_alarm():
    s = score("ratelimit", [finding("ratelimit/limiter.py", 40), finding("x.py", 1)], KEY)
    assert len(s.false_alarms) == 2 and s.caught == [] and s.unmatched == []


@pytest.mark.parametrize(
    "path",
    [
        "metrics/cache.py",
        "./metrics/cache.py",
        "/home/a/review-agent/bench/codebases/metrics/metrics/cache.py",
        "bench\\codebases\\metrics\\metrics\\cache.py",
    ],
)
def test_paths_are_normalised(path):
    assert normalise_path(path, "metrics") == "metrics/cache.py"


def test_totals_across_codebases():
    scores = [
        score(
            "metrics",
            [
                finding("metrics/cache.py", 19, "security"),
                finding("metrics/report.py", 28, "reliability"),  # goes to "empty" (line 27)
                finding("metrics/job.py", 3),
            ],
            KEY,
        ),
        score("ratelimit", [finding("ratelimit/bucket.py", 9)], KEY),
    ]
    t = totals(scores, KEY)
    assert (t.planted, t.caught, t.labelled_right, t.unmatched, t.false_alarms) == (4, 2, 2, 1, 1)


def test_loads_a_key_file(tmp_path):
    path = tmp_path / "key.json"
    path.write_text(
        json.dumps(
            {
                "clean": ["ratelimit"],
                "bugs": [
                    {
                        "id": "x",
                        "codebase": "c",
                        "file": "a.py",
                        "lines": [1, 2],
                        "category": "security",
                        "severity": "high",
                        "title": "t",
                        "description": "d",
                    }
                ],
            }
        )
    )
    key = load_key(path)
    assert key.bugs[0].lines == (1, 2) and key.clean == ("ratelimit",)


def test_a_fix_given_as_code_changes_nothing_in_the_score():
    plain = finding("metrics/cache.py", 19, "security")
    with_code = dataclasses.replace(plain, fix_code="    data = json.loads(raw)", fix_lines=1)
    a, b = score("metrics", [plain], KEY), score("metrics", [with_code], KEY)
    assert [m.bug.id for m in a.caught] == [m.bug.id for m in b.caught] == ["pickle"]
    assert [m.category_agrees for m in a.caught] == [m.category_agrees for m in b.caught]
    assert {x.id for x in a.missed} == {x.id for x in b.missed}
