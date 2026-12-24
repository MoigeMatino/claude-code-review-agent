import asyncio
import json

from review_agent import bench
from review_agent.agent import ReviewResult
from review_agent.findings import Finding
from review_agent.freeze import BENCH
from review_agent.scoring import load_key

KEY = load_key(BENCH / "answer_key.json")


def hit(bug_id, category=None):
    """A finding on the bug's last line: where the faulty code is, as a reviewer would cite it."""
    bug = next(b for b in KEY.bugs if b.id == bug_id)
    return Finding(
        bug.title,
        bug.severity,
        category or bug.category,
        bug.file,
        bug.lines[1],
        "impact",
        "why",
        "fix",
        "high",
    )


def fake_reviews(by_codebase, cost=0.10, status=None):
    """A stand-in for review(): canned findings per codebase, a fixed cost per review."""
    calls = []

    async def review_fn(path, *, model, budget_usd):
        calls.append((path.name, model, budget_usd))
        if status and path.name in status:
            return ReviewResult(
                status=status[path.name], model=model, cost_usd=cost, error="stopped"
            )
        return ReviewResult(
            status="ok",
            model=model,
            summary="s",
            findings=by_codebase.get(path.name, []),
            cost_usd=cost,
            turns=5,
            duration_ms=2000,
        )

    review_fn.calls = calls
    return review_fn


FINDINGS = {
    "invoicing": [hit("inv-sql-injection"), hit("inv-coupon-expiry", "security")],
    "filesync": [
        hit("fs-path-traversal"),
        Finding("Odd name", "low", "maintainability", "filesync/cli.py", 12, "i", "w", "f", "low"),
    ],
    "metrics": [],
    "ratelimit": [
        Finding(
            "Eviction resets limits",
            "medium",
            "security",
            "ratelimit/limiter.py",
            44,
            "i",
            "w",
            "f",
            "medium",
        )
    ],
}


def run(review_fn, **kw):
    return asyncio.run(bench.run_benchmark(KEY, review_fn=review_fn, **kw))


def test_every_codebase_is_reviewed_each_run_and_scored():
    fn = fake_reviews(FINDINGS)
    report = run(fn, runs=2, cap_total=10)
    assert len(fn.calls) == 8
    data = bench.to_json(report, KEY)
    first = data["per_run"][0]
    assert (first["caught"], first["planted"], first["labelled_right"]) == (3, 15, 2)
    assert (first["false_alarms"], first["unmatched"], first["unfinished"]) == (1, 1, 0)
    assert first["cost_usd"] == 0.4
    caught = {b["bug"]: b["caught_in_runs"] for b in data["per_bug"]}
    assert caught["inv-sql-injection"] == 2 and caught["met-mean-denominator"] == 0


def test_a_mislabelled_finding_near_a_neighbouring_bug_goes_to_the_neighbour():
    """Known edge of the fixed rules (docs/scoring.md): category first, then distance. A coupon
    finding cited at the function's first line (19) and labelled security lands within 3 lines
    of the token-check bug (14-16), which is security, so it's credited there."""
    coupon_start = Finding(
        "Coupon check", "high", "security", "invoicing/service.py", 19, "i", "w", "f", "high"
    )
    report = run(fake_reviews({"invoicing": [coupon_start]}), runs=1, cap_total=10)
    data = bench.to_json(report, KEY)
    caught = {b["bug"]: b["caught_in_runs"] for b in data["per_bug"]}
    assert caught["inv-token-timing"] == 1 and caught["inv-coupon-expiry"] == 0


def test_the_total_cap_stops_the_run_and_says_so():
    fn = fake_reviews(FINDINGS, cost=0.30)
    report = run(fn, runs=3, cap_total=1.0, cap_per_review=0.5)
    data = bench.to_json(report, KEY)
    assert len(fn.calls) == 4  # 4 x 0.30 = 1.20: the fourth review started with 0.10 left
    skipped = [r for r in data["reviews"] if r["status"] == "skipped"]
    assert len(skipped) == 8 and skipped[0]["skipped"] == "total spending cap reached"


def test_each_review_gets_no_more_than_what_is_left():
    fn = fake_reviews(FINDINGS, cost=0.30)
    run(fn, runs=1, cap_total=1.0, cap_per_review=0.5)
    budgets = [round(b, 2) for _, _, b in fn.calls]
    assert budgets == [0.5, 0.5, 0.4, 0.1]


def test_an_unfinished_review_is_reported_not_scored_as_clean():
    fn = fake_reviews(FINDINGS, status={"metrics": "over_budget"})
    data = bench.to_json(run(fn, runs=1, cap_total=10), KEY)
    assert data["per_run"][0]["unfinished"] == 1
    metrics = next(r for r in data["reviews"] if r["codebase"] == "metrics")
    assert metrics["status"] == "over_budget" and "caught" not in metrics


def test_the_report_files(tmp_path):
    fn = fake_reviews(FINDINGS, status={"metrics": "max_turns"})
    data = bench.to_json(run(fn, runs=1, cap_total=10), KEY)
    md_path = bench.write_report(data, tmp_path)
    md = md_path.read_text()
    assert "| 1 | 3 / 15 | 2 | 1 | 1 | 0 | 1 |" in md
    assert "SQL injection in customer search | invoicing | security | 1 of 1" in md
    assert "run 1, metrics: max_turns (stopped)" in md
    assert "`filesync/cli.py:12` [low, maintainability] Odd name" in md
    saved = json.loads(md_path.with_suffix(".json").read_text())
    assert saved["fingerprints"] == bench.current() and saved["model"] == "claude-sonnet-5-6"


def test_without_yes_nothing_runs(capsys, tmp_path):
    fn = fake_reviews(FINDINGS)
    assert bench.main([], review_fn=fn, out_dir=tmp_path) == 0
    assert fn.calls == [] and not list(tmp_path.iterdir())
    assert "at most $5.00" in capsys.readouterr().out


def test_with_yes_it_runs_and_writes_a_report(capsys, tmp_path):
    fn = fake_reviews(FINDINGS)
    assert bench.main(["--yes", "--runs", "1"], review_fn=fn, out_dir=tmp_path) == 0
    assert len(fn.calls) == 4
    assert "caught 3/15" in capsys.readouterr().out
    assert len(list(tmp_path.glob("bench-*.md"))) == 1


def test_refuses_to_run_on_a_changed_benchmark(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(bench, "frozen_ok", lambda: False)
    fn = fake_reviews(FINDINGS)
    assert bench.main(["--yes"], review_fn=fn, out_dir=tmp_path) == 2
    assert fn.calls == [] and "changed since it was frozen" in capsys.readouterr().err


def test_strengths_are_recorded_but_never_scored():
    """Praise that names a planted bug's file and line must not count as catching it."""
    praise = ["Customer search in invoicing/store.py line 50 is clean and well tested."]

    def with_strengths(fn):
        async def review_fn(path, **kw):
            r = await fn(path, **kw)
            r.strengths = praise
            return r

        return review_fn

    plain = bench.to_json(run(fake_reviews({}), runs=1, cap_total=10), KEY)
    praised = bench.to_json(run(with_strengths(fake_reviews({})), runs=1, cap_total=10), KEY)
    assert praised["per_bug"] == plain["per_bug"]
    assert all(b["caught_in_runs"] == 0 for b in praised["per_bug"])
    assert praised["reviews"][0]["strengths"] == praise
