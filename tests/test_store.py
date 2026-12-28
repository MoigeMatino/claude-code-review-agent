"""Saved reviews and answers: a real SQLite file in a temporary folder."""

import sqlite3

import pytest

from review_agent.agent import ReviewResult
from review_agent.findings import parse_review
from review_agent.store import SCHEMA_VERSION, Store, StoreError, default_path
from tests.fakes import GOOD_REVIEW


def finished(findings=True) -> ReviewResult:
    parsed = parse_review(GOOD_REVIEW)
    return ReviewResult(
        status="ok",
        summary=parsed.summary,
        strengths=parsed.strengths,
        findings=parsed.findings if findings else [],
        model="claude-sonnet-5-6",
        cost_usd=0.0123,
        turns=6,
        duration_ms=8400,
    )


def rows(store, sql):
    with sqlite3.connect(store.path) as db:
        return db.execute(sql).fetchall()


def test_the_default_place_is_your_data_folder_and_the_demo_has_its_own(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert default_path() == tmp_path / "review-agent" / "reviews.db"
    assert default_path(demo=True) == tmp_path / "review-agent" / "demo.db"


def test_a_review_is_saved_whole(tmp_path):
    store = Store(tmp_path / "r.db")
    branch = {"branch": "invoice-coupons", "base": "main", "count": 2, "files": ["a.py", "b.py"]}
    review_id = store.save_review(finished(), "/code/shop", branch)
    assert rows(
        store, "SELECT folder, branch, base, files_changed, model, status, turns FROM reviews"
    ) == [("/code/shop", "invoice-coupons", "main", 2, "claude-sonnet-5-6", "ok", 6)]
    assert rows(store, "SELECT review_id, position, file, line, category FROM findings") == [
        (review_id, 0, "shop/cart.py", 42, "correctness"),
        (review_id, 1, "shop/cart.py", 1, "maintainability"),
    ]
    assert [t for (t,) in rows(store, "SELECT text FROM strengths ORDER BY position")] == (
        GOOD_REVIEW["strengths"]
    )


def test_a_whole_folder_review_has_no_branch(tmp_path):
    store = Store(tmp_path / "r.db")
    store.save_review(finished(findings=False), "/code/shop")
    assert rows(store, "SELECT branch, base, files_changed FROM reviews") == [(None, None, None)]


def test_answers_are_kept_and_a_new_answer_replaces_the_old(tmp_path):
    store = Store(tmp_path / "r.db")
    review_id = store.save_review(finished(), "/code/shop")
    store.answer(review_id, 0, "later")
    store.answer(review_id, 1, "nope")
    store.answer(review_id, 0, "got")
    assert store.answers(review_id) == {0: "got", 1: "nope"}


def test_answers_survive_a_restart(tmp_path):
    review_id = Store(tmp_path / "r.db").save_review(finished(), "/code/shop")
    Store(tmp_path / "r.db").answer(review_id, 1, "nope")
    assert Store(tmp_path / "r.db").answers(review_id) == {1: "nope"}


def test_an_answer_must_be_one_of_three_and_its_note_must_exist(tmp_path):
    store = Store(tmp_path / "r.db")
    review_id = store.save_review(finished(), "/code/shop")
    with pytest.raises(ValueError):
        store.answer(review_id, 0, "fixed")
    with pytest.raises(LookupError):
        store.answer(review_id, 9, "got")
    with pytest.raises(sqlite3.IntegrityError):  # the database refuses it too
        with sqlite3.connect(store.path) as db:
            db.execute("INSERT INTO answers VALUES (1, 'maybe', 'now')")


def test_the_file_is_yours_alone(tmp_path):
    store = Store(tmp_path / "data" / "r.db")
    assert store.path.stat().st_mode & 0o777 == 0o600


def test_the_schema_has_a_version_and_a_newer_one_is_refused(tmp_path):
    store = Store(tmp_path / "r.db")
    assert rows(store, "PRAGMA user_version") == [(SCHEMA_VERSION,)]
    with sqlite3.connect(store.path) as db:
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    with pytest.raises(StoreError, match="newer version"):
        Store(tmp_path / "r.db")


def test_a_failed_save_leaves_nothing_half_written(tmp_path):
    store = Store(tmp_path / "r.db")
    broken = finished()
    broken.findings[1] = None  # fails halfway through the findings
    with pytest.raises(AttributeError):
        store.save_review(broken, "/code/shop")
    assert rows(store, "SELECT count(*) FROM reviews") == [(0,)]
    assert rows(store, "SELECT count(*) FROM findings") == [(0,)]


def test_a_version_1_file_is_moved_up_and_keeps_its_reviews(tmp_path):
    from review_agent.store import SCHEMA

    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.execute("PRAGMA user_version = 1")
        db.execute(
            "INSERT INTO reviews (started_at, folder, model, status, summary, cost_usd, turns,"
            " duration_ms) VALUES ('2026-12-01T00:00:00+00:00', '/old', 'm', 'ok', '', 0, 1, 1)"
        )
    store = Store(path)
    assert rows(store, "PRAGMA user_version") == [(SCHEMA_VERSION,)]
    assert rows(store, "SELECT folder, cap_usd FROM reviews") == [("/old", None)]
    assert store.recent()[0]["folder"] == "/old"


def test_a_saved_review_comes_back_whole(tmp_path):
    store = Store(tmp_path / "r.db")
    branch = {"branch": "coupons", "base": "main", "count": 2}
    review_id = store.save_review(finished(), "/code/shop", branch, cap_usd=0.5)
    store.answer(review_id, 1, "nope")
    saved = store.load(review_id)
    assert saved["result"] == finished()
    assert (saved["folder"], saved["branch"], saved["cap_usd"]) == ("/code/shop", branch, 0.5)
    assert saved["answers"] == {1: "nope"}
    assert store.load(99) is None


def test_recent_reviews_are_newest_first_with_their_counts(tmp_path):
    store = Store(tmp_path / "r.db")
    store.save_review(finished(), "/a", started_at="2026-12-01T00:00:00+00:00")
    store.save_review(
        ReviewResult(status="over_budget", model="m"),
        "/b",
        started_at="2026-12-02T00:00:00+00:00",
        cap_usd=0.25,
    )
    recent = store.recent()
    assert [(r["folder"], r["status"], r["findings"], r["cap_usd"]) for r in recent] == [
        ("/b", "over_budget", 0, 0.25),
        ("/a", "ok", 2, None),
    ]
