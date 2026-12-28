import dataclasses
import json

from review_agent.agent import ReviewResult
from review_agent.cli import EXIT_FAILED, EXIT_FINDINGS, EXIT_OK, main
from review_agent.findings import parse_review
from tests.fakes import GOOD_REVIEW


def fake_review(result):
    async def review_fn(path, **kwargs):
        fake_review.kwargs = kwargs
        return result

    return review_fn


def reviewed(findings=True):
    parsed = parse_review(
        GOOD_REVIEW if findings else {"summary": "Sound.", "strengths": [], "findings": []}
    )
    return ReviewResult(
        status="ok",
        summary=parsed.summary,
        strengths=parsed.strengths,
        findings=parsed.findings,
        model="claude-sonnet-5-6",
        cost_usd=0.0123,
        turns=6,
        duration_ms=8400,
    )


def test_prints_findings_and_cost_and_exits_1(capsys):
    code = main(["."], review_fn=fake_review(reviewed()))
    out = capsys.readouterr().out
    assert code == EXIT_FINDINGS
    assert "[high] shop/cart.py:42  Discount applied twice" in out
    assert "$0.0123" in out
    assert "What could happen: Customers get the discount twice" in out
    assert "What's good:\n  + Prices are kept in whole cents" in out


def test_a_clean_review_exits_0(capsys):
    assert main(["."], review_fn=fake_review(reviewed(findings=False))) == EXIT_OK
    assert "No findings." in capsys.readouterr().out


def test_a_failed_review_exits_2_and_says_why(capsys):
    failed = ReviewResult(status="over_budget", model="m", cost_usd=0.51)
    assert main(["."], review_fn=fake_review(failed)) == EXIT_FAILED
    assert "did not finish: over_budget" in capsys.readouterr().out


def test_json_output(capsys):
    main([".", "--json"], review_fn=fake_review(reviewed()))
    data = json.loads(capsys.readouterr().out)
    assert data["findings"][0]["line"] == 42 and data["cost_usd"] == 0.0123


def test_flags_reach_the_review(capsys):
    main(
        [".", "--max-cost", "0.2", "--max-turns", "9", "--model", "x", "--focus", "auth"],
        review_fn=fake_review(reviewed()),
    )
    assert fake_review.kwargs | {"on_progress": None} == {
        "model": "x",
        "budget_usd": 0.2,
        "max_turns": 9,
        "focus": "auth",
        "files": None,  # the whole folder unless --changes
        "on_progress": None,
    }


def test_prints_a_fix_given_as_code(capsys):
    result = reviewed()
    first = dataclasses.replace(result.findings[0], fix_code="    x = 1\n    y = 2", fix_lines=2)
    main(["."], review_fn=fake_review(dataclasses.replace(result, findings=[first])))
    out = capsys.readouterr().out
    assert "    Try this instead (lines 42-43):\n      |     x = 1\n      |     y = 2" in out


def test_a_fix_in_words_only_prints_no_code(capsys):
    main(["."], review_fn=fake_review(reviewed()))
    assert "Try this instead" not in capsys.readouterr().out


def test_changes_outside_git_reviews_the_whole_folder(capsys, tmp_path):
    main([str(tmp_path), "--changes"], review_fn=fake_review(reviewed()))
    assert fake_review.kwargs["files"] is None
    assert "Not a git repository: reviewing the whole folder." in capsys.readouterr().err


def test_changes_on_a_branch_reviews_only_those_files(capsys, tmp_path):
    from tests.test_changes import run, write

    run(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "a.py")
    run(tmp_path, "add", ".")
    run(tmp_path, "commit", "-q", "-m", "start")
    run(tmp_path, "checkout", "-q", "-b", "feature")
    write(tmp_path, "b.py")
    main([str(tmp_path), "--changes"], review_fn=fake_review(reviewed()))
    assert fake_review.kwargs["files"] == ["b.py"]
    assert "feature → main · 1 files" in capsys.readouterr().err


def test_an_unknown_base_stops_before_any_review(capsys, tmp_path):
    from tests.test_changes import run, write

    run(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "a.py")
    run(tmp_path, "add", ".")
    run(tmp_path, "commit", "-q", "-m", "start")
    fake_review.kwargs = None
    assert main([str(tmp_path), "--base", "nope"], review_fn=fake_review(reviewed())) == 2
    assert fake_review.kwargs is None
    assert "There's no branch called nope here." in capsys.readouterr().err
