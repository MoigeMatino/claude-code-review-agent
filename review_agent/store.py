"""Saved reviews and your answers: one SQLite file on this computer.

What's kept: when each review ran, on which folder and branch, what it found, and how you answered
each note ("Got it", "Later", "Not a problem here"). Nothing leaves this computer. The tables are
described, with questions you can ask them, in docs/data.md.

Real reviews and demo reviews go to separate files, so the demo never mixes with your history.
Delete the file to forget everything.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from .agent import ReviewResult

SCHEMA_VERSION = 1
ANSWERS = ("got", "later", "nope")  # Got it · Later · Not a problem here

SCHEMA = """
CREATE TABLE reviews (
    id            INTEGER PRIMARY KEY,
    started_at    TEXT NOT NULL,              -- UTC, ISO 8601
    folder        TEXT NOT NULL,
    branch        TEXT,                       -- set when only the branch's changes were reviewed
    base          TEXT,
    files_changed INTEGER,                    -- how many files the branch changed
    model         TEXT NOT NULL,
    status        TEXT NOT NULL,              -- ok, over_budget, max_turns, invalid_output, error
    summary       TEXT NOT NULL,
    cost_usd      REAL NOT NULL,
    turns         INTEGER NOT NULL,
    duration_ms   INTEGER NOT NULL
);
CREATE TABLE findings (
    id          INTEGER PRIMARY KEY,
    review_id   INTEGER NOT NULL REFERENCES reviews(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,             -- order in the review, from 0
    file        TEXT NOT NULL,
    line        INTEGER NOT NULL,
    severity    TEXT NOT NULL,
    category    TEXT NOT NULL,
    confidence  TEXT NOT NULL,
    title       TEXT NOT NULL,
    impact      TEXT NOT NULL,
    explanation TEXT NOT NULL,
    suggestion  TEXT NOT NULL,
    fix_code    TEXT NOT NULL,
    fix_lines   INTEGER NOT NULL,
    UNIQUE (review_id, position)
);
CREATE TABLE strengths (
    review_id INTEGER NOT NULL REFERENCES reviews(id) ON DELETE CASCADE,
    position  INTEGER NOT NULL,
    text      TEXT NOT NULL,
    PRIMARY KEY (review_id, position)
);
CREATE TABLE answers (                        -- your latest answer to each note
    finding_id  INTEGER PRIMARY KEY REFERENCES findings(id) ON DELETE CASCADE,
    answer      TEXT NOT NULL CHECK (answer IN ('got', 'later', 'nope')),
    answered_at TEXT NOT NULL
);
"""


class StoreError(RuntimeError):
    """The saved data can't be used, said in plain words."""


def default_path(demo: bool = False) -> Path:
    """~/.local/share/review-agent/reviews.db, or demo.db; XDG_DATA_HOME moves it."""
    data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data) / "review-agent" / ("demo.db" if demo else "reviews.db")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                db.executescript(SCHEMA)
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version > SCHEMA_VERSION:
                raise StoreError(
                    f"{self.path} was made by a newer version of review agent. Update, or move "
                    "the file away to start afresh."
                )
        self.path.chmod(0o600)  # your code and folder names: yours to read only

    def connect(self) -> _Transaction:
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA foreign_keys = ON")
        return _Transaction(db)

    def save_review(
        self,
        result: ReviewResult,
        folder: str,
        branch: dict | None = None,
        started_at: str | None = None,
    ) -> int:
        """Save a finished review with its findings and strengths; its id."""
        b = branch or {}
        with self.connect() as db:
            review_id = db.execute(
                "INSERT INTO reviews (started_at, folder, branch, base, files_changed, model,"
                " status, summary, cost_usd, turns, duration_ms)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    started_at or now(),
                    folder,
                    b.get("branch"),
                    b.get("base"),
                    b.get("count"),
                    result.model,
                    result.status,
                    result.summary,
                    result.cost_usd,
                    result.turns,
                    result.duration_ms,
                ),
            ).lastrowid
            db.executemany(
                "INSERT INTO findings (review_id, position, file, line, severity, category,"
                " confidence, title, impact, explanation, suggestion, fix_code, fix_lines)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        review_id,
                        i,
                        f.file,
                        f.line,
                        f.severity,
                        f.category,
                        f.confidence,
                        f.title,
                        f.impact,
                        f.explanation,
                        f.suggestion,
                        f.fix_code,
                        f.fix_lines,
                    )
                    for i, f in enumerate(result.findings)
                ],
            )
            db.executemany(
                "INSERT INTO strengths (review_id, position, text) VALUES (?, ?, ?)",
                [(review_id, i, s) for i, s in enumerate(result.strengths)],
            )
        return review_id

    def answer(self, review_id: int, position: int, answer: str) -> None:
        """Keep your answer to one note, replacing any earlier one."""
        if answer not in ANSWERS:
            raise ValueError(f"answer must be one of {', '.join(ANSWERS)}")
        with self.connect() as db:
            row = db.execute(
                "SELECT id FROM findings WHERE review_id = ? AND position = ?",
                (review_id, position),
            ).fetchone()
            if row is None:
                raise LookupError("No such note in this review.")
            db.execute(
                "INSERT INTO answers (finding_id, answer, answered_at) VALUES (?, ?, ?)"
                " ON CONFLICT (finding_id) DO UPDATE SET"
                " answer = excluded.answer, answered_at = excluded.answered_at",
                (row[0], answer, now()),
            )

    def branch_history(self) -> list[set[str]]:
        """The kinds of problem in each finished review of a branch's changes, oldest first.

        Notes answered "Not a problem here" are left out: they were false alarms.
        """
        with self.connect() as db:
            reviews = db.execute(
                "SELECT id FROM reviews WHERE status = 'ok' AND files_changed > 0"
                " ORDER BY started_at, id"
            ).fetchall()
            found = db.execute(
                "SELECT f.review_id, f.category FROM findings f"
                " LEFT JOIN answers a ON a.finding_id = f.id"
                " WHERE a.answer IS NOT 'nope'"
            ).fetchall()
        kinds: dict[int, set[str]] = {review_id: set() for (review_id,) in reviews}
        for review_id, category in found:
            if review_id in kinds:
                kinds[review_id].add(category)
        return list(kinds.values())

    def answers(self, review_id: int) -> dict[int, str]:
        """Your answers in one review, by the note's position."""
        with self.connect() as db:
            rows = db.execute(
                "SELECT f.position, a.answer FROM answers a JOIN findings f ON f.id = a.finding_id"
                " WHERE f.review_id = ? ORDER BY f.position",
                (review_id,),
            ).fetchall()
        return dict(rows)


class _Transaction:
    """`with store.connect() as db:` commits on success, rolls back on error, always closes."""

    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def __enter__(self) -> sqlite3.Connection:
        return self.db.__enter__()

    def __exit__(self, *exc) -> None:
        try:
            self.db.__exit__(*exc)
        finally:
            self.db.close()
