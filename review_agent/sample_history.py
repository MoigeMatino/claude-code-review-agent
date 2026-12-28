"""A made-up history for the demo, so "What you're getting better at" has something to show.

`make demo-history` writes seven reviews of a pretend project's branches into the demo's own
file, dated over the past five weeks. It never touches your real reviews: it writes only to a
file named demo.db, and replaces any earlier sample. Every sample review is in the folder
SAMPLE_FOLDER, so it's easy to tell apart, or to delete:

    DELETE FROM reviews WHERE folder = '/sample/shop';

The story it tells: security problems came up in three of the first four reviews and not
since; problems with edge cases keep coming up; one reliability note was a false alarm.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .agent import ReviewResult
from .findings import Finding
from .store import Store, default_path

SAMPLE_FOLDER = "/sample/shop"
MODEL = "sample history (made up)"

# (days ago, branch, files changed, [(category, severity, file, line, title)], false alarms)
REVIEWS = [
    (
        35,
        "search-page",
        4,
        [
            ("security", "critical", "shop/search.py", 18, "Search text is pasted into the SQL"),
            ("correctness", "medium", "shop/cart.py", 40, "An empty cart shows a total of None"),
        ],
        set(),
    ),
    (
        30,
        "order-emails",
        3,
        [
            ("security", "high", "shop/email.py", 22, "Customer names go into the email unescaped"),
            ("maintainability", "low", "shop/email.py", 5, "Three copies of the same template"),
        ],
        set(),
    ),
    (
        24,
        "discounts",
        5,
        [
            ("security", "high", "shop/api.py", 61, "Anyone can set any discount through the API"),
            ("correctness", "high", "shop/discount.py", 12, "A coupon is valid one day too long"),
            ("performance", "medium", "shop/orders.py", 88, "One query per order line"),
        ],
        set(),
    ),
    (
        18,
        "stock-sync",
        3,
        [
            (
                "correctness",
                "medium",
                "shop/stock.py",
                30,
                "Stock of exactly zero counts as in stock",
            ),
            ("reliability", "medium", "shop/sync.py", 14, "The sync stops if the supplier is down"),
        ],
        {"reliability"},
    ),
    (
        12,
        "returns",
        4,
        [
            (
                "correctness",
                "high",
                "shop/returns.py",
                27,
                "Returns on the last allowed day are refused",
            ),
            ("maintainability", "low", "shop/returns.py", 3, "A 90-line function"),
        ],
        set(),
    ),
    (
        6,
        "reports",
        2,
        [
            (
                "performance",
                "medium",
                "shop/reports.py",
                45,
                "The monthly report reads every order",
            ),
        ],
        set(),
    ),
    (
        2,
        "gift-cards",
        3,
        [
            (
                "correctness",
                "medium",
                "shop/gift.py",
                19,
                "A card worth exactly the total isn't enough",
            ),
        ],
        set(),
    ),
]


def write(store: Store, today: datetime | None = None) -> int:
    """Replace any earlier sample in `store` with this one; how many reviews were written."""
    today = today or datetime.now(UTC)
    with store.connect() as db:
        db.execute("DELETE FROM reviews WHERE folder = ?", (SAMPLE_FOLDER,))
    for days, branch, files, notes, false_alarms in REVIEWS:
        findings = [
            Finding(
                title=title,
                severity=severity,
                category=category,
                file=file,
                line=line,
                impact="(sample)",
                explanation="(sample)",
                suggestion="(sample)",
                confidence="high",
            )
            for category, severity, file, line, title in notes
        ]
        result = ReviewResult(
            status="ok", summary=f"Sample review of {branch}.", findings=findings, model=MODEL
        )
        review_id = store.save_review(
            result,
            SAMPLE_FOLDER,
            {"branch": branch, "base": "main", "count": files},
            started_at=(today - timedelta(days=days)).isoformat(timespec="seconds"),
        )
        for position, finding in enumerate(findings):
            answer = "nope" if finding.category in false_alarms else "got"
            store.answer(review_id, position, answer)
    return len(REVIEWS)


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path(demo=True)
    if path.name != "demo.db":
        print(f"The sample history goes only into a demo.db file, not {path}.", file=sys.stderr)
        return 1
    count = write(Store(path))
    print(f"Wrote {count} sample reviews to {path} (folder {SAMPLE_FOLDER}).")
    print("Run make demo and open the start page, or make demo-db to look at them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
