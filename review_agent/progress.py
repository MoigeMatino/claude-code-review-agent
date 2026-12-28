"""What you're getting better at: kinds of problem that came up before and haven't since.

Built only from saved reviews of a branch's changes, because they show code you just wrote. A
whole-folder review keeps finding the same old code, which says nothing about you. Notes you
answered "Not a problem here" don't count: they were false alarms.

It compares your last few reviews with the ones before, by kind of problem, and says nothing
until there are enough to compare. No scores, ranks or streaks (docs/product.md).
"""

from __future__ import annotations

MIN_REVIEWS = 5  # fewer than this and any "trend" is noise
RECENT = 3  # the last few reviews, compared with all the ones before
SEEN_BEFORE = 2  # a kind of problem must have come up at least this often to have gone away
STILL_COMING = 2  # ... or this often in the recent reviews to be "still coming up"


def progress(history: list[set[str]]) -> dict:
    """`history`: the kinds of problem in each review, oldest first."""
    if len(history) < MIN_REVIEWS:
        return {"enough": False, "reviews": len(history), "needed": MIN_REVIEWS}
    earlier, recent = history[:-RECENT], history[-RECENT:]

    def count(reviews: list[set[str]], category: str) -> int:
        return sum(category in r for r in reviews)

    kinds = sorted(set().union(*history))
    better = [
        {"category": c, "earlier": count(earlier, c), "earlier_of": len(earlier)}
        for c in kinds
        if count(earlier, c) >= SEEN_BEFORE and count(recent, c) == 0
    ]
    again = [
        {"category": c, "recent": count(recent, c), "recent_of": len(recent)}
        for c in kinds
        if count(recent, c) >= STILL_COMING
    ]
    better.sort(key=lambda t: -t["earlier"])
    again.sort(key=lambda t: -t["recent"])
    return {
        "enough": True,
        "reviews": len(history),
        "recent": len(recent),
        "better": better,
        "again": again,
    }
