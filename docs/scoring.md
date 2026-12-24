# How a review is scored

Fixed on 24 December 2026, before any live run. Changing these rules after seeing results would
make the scores meaningless; any change goes in the build log with its reason, and every earlier
run is re-scored under the new rules.

**A catch.** A finding catches a planted bug when it names the same file (relative to the
codebase folder) and its line is inside the bug's line range, give or take **3 lines**.

**Category is reported, not required.** Whether the finding's category matches the bug's is
counted as "labelled right", but a different label still counts as a catch. Categories overlap: a
crash on an empty log is fairly called reliability or correctness. The benchmark measures finding
bugs, not labelling them.

**One to one.** Each finding catches at most one bug, and each bug is caught at most once. When a
finding could match several bugs on neighbouring lines, it goes to the one whose category agrees,
then the nearest, then the first in the key.

**Everything else:**

| Finding | Counts as |
| --- | --- |
| Another finding on a bug already caught | a duplicate (neither a catch nor a false alarm) |
| Any finding in the clean codebase (`ratelimit`) | a false alarm |
| A finding matching no bug, elsewhere | unmatched: a person triages it as a real extra issue or a false alarm |

**Reported per run:** caught out of 15, labelled right, duplicates, unmatched, false alarms on the
clean codebase, and the cost, tokens and time per review.

The code is `review_agent/scoring.py`; `tests/test_scoring.py` pins every rule above.
