"""What you're getting better at: quiet until there's enough, then only what the history shows."""

import sqlite3
from datetime import UTC, datetime

from review_agent import sample_history
from review_agent.agent import ReviewResult
from review_agent.findings import Finding
from review_agent.progress import MIN_REVIEWS, progress
from review_agent.store import Store

S, C, P = "security", "correctness", "performance"


def test_it_says_nothing_until_there_are_enough_reviews():
    for n in range(MIN_REVIEWS):
        assert progress([{S}] * n) == {"enough": False, "reviews": n, "needed": MIN_REVIEWS}


def test_a_kind_of_problem_that_stopped_coming_up_is_named():
    result = progress([{S, C}, {S}, {C}, set(), {C}, set()])
    assert result["better"] == [{"category": S, "earlier": 2, "earlier_of": 3}]
    assert result["recent"] == 3


def test_once_is_not_enough_to_have_gone_away():
    assert progress([{S}, set(), set(), set(), set()])["better"] == []


def test_one_recent_return_means_it_hasnt_gone_away():
    assert progress([{S}, {S}, set(), {S}, set()])["better"] == []


def test_what_keeps_coming_up_is_named_too():
    result = progress([set(), set(), {C}, {C, P}, {C}])
    assert result["again"] == [{"category": C, "recent": 3, "recent_of": 3}]
    assert result["better"] == []


def test_there_are_no_scores_anywhere():
    result = progress([{S}, {S}, {C}, set(), set(), set()])
    words = str(result).lower()
    for score_word in ("score", "rank", "streak", "points", "level", "percent"):
        assert score_word not in words


# --- from the saved reviews ---


def save(store, categories, files=3, status="ok", nope=()):
    findings = [
        Finding(c, "medium", c, "a.py", i + 1, "x", "x", "x", "high")
        for i, c in enumerate(categories)
    ]
    branch = {"branch": "b", "base": "main", "count": files} if files else None
    review_id = store.save_review(
        ReviewResult(status=status, findings=findings, model="m"), "/code", branch
    )
    for i, c in enumerate(categories):
        if c in nope:
            store.answer(review_id, i, "nope")
    return review_id


def test_history_counts_only_finished_reviews_of_changes_oldest_first(tmp_path):
    store = Store(tmp_path / "r.db")
    save(store, [S])
    save(store, [C], files=None)  # whole folder: old code, not yours
    save(store, [P], status="over_budget")  # didn't finish
    save(store, [C, P])
    assert store.branch_history() == [{S}, {C, P}]


def test_false_alarms_do_not_count(tmp_path):
    store = Store(tmp_path / "r.db")
    save(store, [S, C], nope={S})
    assert store.branch_history() == [{C}]


def test_a_review_with_nothing_found_still_counts(tmp_path):
    store = Store(tmp_path / "r.db")
    save(store, [])
    assert store.branch_history() == [set()]


# --- the demo's made-up history ---


def test_the_sample_history_tells_its_story(tmp_path):
    store = Store(tmp_path / "demo.db")
    assert sample_history.write(store, today=datetime(2026, 12, 28, tzinfo=UTC)) == 7
    result = progress(store.branch_history())
    assert [t["category"] for t in result["better"]] == [S]
    assert [t["category"] for t in result["again"]] == [C]


def test_the_sample_replaces_itself_and_leaves_your_reviews_alone(tmp_path):
    store = Store(tmp_path / "demo.db")
    save(store, [P])
    sample_history.write(store)
    sample_history.write(store)
    with sqlite3.connect(store.path) as db:
        folders = db.execute("SELECT folder, count(*) FROM reviews GROUP BY folder").fetchall()
    assert sorted(folders) == [("/code", 1), (sample_history.SAMPLE_FOLDER, 7)]


def test_the_sample_goes_only_into_a_demo_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["x", str(tmp_path / "reviews.db")])
    assert sample_history.main() == 1
    assert not (tmp_path / "reviews.db").exists()
    assert "only into a demo.db" in capsys.readouterr().err
    monkeypatch.setattr("sys.argv", ["x", str(tmp_path / "demo.db")])
    assert sample_history.main() == 0
