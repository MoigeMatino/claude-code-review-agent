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
from .findings import Finding

SCHEMA_VERSION = 2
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


# Each later version's changes, applied in order to a file made by an earlier one. Only ever add
# to this list: a file on someone's computer may be at any earlier version.
MIGRATIONS = {
    2: "ALTER TABLE reviews ADD COLUMN cap_usd REAL",  # so a stopped review can name its cap
}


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
            if version > SCHEMA_VERSION:
                raise StoreError(
                    f"{self.path} was made by a newer version of review agent. Update, or move "
                    "the file away to start afresh."
                )
            if version == 0:
                db.executescript(SCHEMA)  # version 1
                version = 1
            for step in range(version + 1, SCHEMA_VERSION + 1):
                db.execute(MIGRATIONS[step])
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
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
        cap_usd: float | None = None,
    ) -> int:
        """Save a finished review with its findings and strengths; its id."""
        b = branch or {}
        with self.connect() as db:
            review_id = db.execute(
                "INSERT INTO reviews (started_at, folder, branch, base, files_changed, model,"
                " status, summary, cost_usd, turns, duration_ms, cap_usd)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
                    cap_usd,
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

    def recent(self, limit: int = 10) -> list[dict]:
        """The latest reviews, newest first, as the start page lists them."""
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT r.id, r.started_at, r.folder, r.branch, r.base, r.files_changed, r.status,"
                " r.cost_usd, r.cap_usd, count(f.id) AS findings"
                " FROM reviews r LEFT JOIN findings f ON f.review_id = r.id"
                " GROUP BY r.id ORDER BY r.started_at DESC, r.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def load(self, review_id: int) -> dict | None:
        """One saved review, whole: the result, where it ran, the cap, and your answers."""
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            r = db.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
            if r is None:
                return None
            findings = db.execute(
                "SELECT * FROM findings WHERE review_id = ? ORDER BY position", (review_id,)
            ).fetchall()
            strengths = db.execute(
                "SELECT text FROM strengths WHERE review_id = ? ORDER BY position", (review_id,)
            ).fetchall()
        result = ReviewResult(
            status=r["status"],
            summary=r["summary"],
            strengths=[s["text"] for s in strengths],
            findings=[Finding(**{k: f[k] for k in Finding.__dataclass_fields__}) for f in findings],
            model=r["model"],
            cost_usd=r["cost_usd"],
            turns=r["turns"],
            duration_ms=r["duration_ms"],
        )
        branch = (
            {"branch": r["branch"], "base": r["base"], "count": r["files_changed"]}
            if r["branch"]
            else None
        )
        return {
            "id": r["id"],
            "started_at": r["started_at"],
            "folder": r["folder"],
            "branch": branch,
            "cap_usd": r["cap_usd"],
            "result": result,
            "answers": self.answers(review_id),
        }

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
