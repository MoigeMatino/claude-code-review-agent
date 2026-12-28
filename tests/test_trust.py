"""How much to trust the reviewer: numbers exactly as the report files have them."""

import json
from pathlib import Path

from review_agent.bench import to_json
from review_agent.trust import planted, trust

SAMPLES = Path(__file__).parent / "fixtures" / "reports"


def test_with_no_reports_it_says_not_measured_yet(tmp_path):
    t = trust(tmp_path)
    assert (t["measured"], t["models"], t["unreadable"]) == (False, [], [])
    assert t["benchmark"] == {
        "bugs": 15,
        "codebases": ["filesync", "invoicing", "metrics"],
        "clean": ["ratelimit"],
    }


def test_numbers_match_the_report_files_exactly():
    t = trust(SAMPLES)
    [model] = t["models"]
    latest = model["latest"]
    data = json.loads((SAMPLES / latest["file"]).read_text())
    assert latest["caught"] == [r["caught"] for r in data["per_run"]]
    assert latest["labelled_right"] == [r["labelled_right"] for r in data["per_run"]]
    assert latest["false_alarms"] == [r["false_alarms"] for r in data["per_run"]]
    assert latest["unmatched"] == [r["unmatched"] for r in data["per_run"]]
    assert latest["cost_usd"] == data["cost_usd"]
    assert latest["cost_per_review_usd"] == round(data["cost_usd"] / len(data["reviews"]), 4)


def test_the_newest_report_leads_and_older_ones_show_the_trend():
    [model] = trust(SAMPLES)["models"]
    assert model["latest"]["started"].startswith("2026-12-27")
    assert [e["started"][:10] for e in model["earlier"]] == ["2026-12-20"]


def test_an_unreadable_report_is_named_not_hidden(tmp_path):
    (tmp_path / "bench-broken.json").write_text("{not json")
    (tmp_path / "bench-empty.json").write_text("{}")
    t = trust(tmp_path)
    assert t["measured"] is False
    assert t["unreadable"] == ["bench-broken.json", "bench-empty.json"]


def test_it_reads_the_shape_the_benchmark_writes(tmp_path):
    """A report made by the real benchmark code, not a hand-written one."""
    from review_agent.agent import ReviewResult
    from review_agent.bench import BenchReport, ReviewRecord
    from review_agent.freeze import BENCH
    from review_agent.scoring import load_key, score

    key = load_key(BENCH / "answer_key.json")
    report = BenchReport("m", 1, "2026-12-28T00:00:00+00:00", "abc", {}, 0.5, 5.0)
    for codebase in ["filesync", "invoicing", "metrics", "ratelimit"]:
        result = ReviewResult(status="ok", cost_usd=0.1)
        report.records.append(ReviewRecord(1, codebase, result, score(codebase, [], key)))
    (tmp_path / "bench-real-shape.json").write_text(json.dumps(to_json(report, key)))
    [model] = trust(tmp_path)["models"]
    assert (model["latest"]["caught"], model["latest"]["reviews"]) == ([0], 4)
    assert model["latest"]["cost_per_review_usd"] == 0.1


def test_the_benchmark_count_is_only_a_count():
    """The page learns how many bugs were planted, never where: no answers leave the key."""
    assert set(planted()) == {"bugs", "codebases", "clean"}
