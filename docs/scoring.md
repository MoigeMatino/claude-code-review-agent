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

**Strengths are not findings (#31).** A review also names up to three things done well. The scorer
never sees them: praise that mentions a planted bug's file and line catches nothing, and isn't a
false alarm. The report records them. This adds no rule; it says what the rules apply to.

**Fixes are not scored (#36).** The suggestion, and the fix as code when there is one, are ignored
by the scorer: a finding scores the same with or without them. Whether the fixes are right is not
measured yet.

**A known edge (found 24 December, rule unchanged).** Because category is tried before distance, a
finding that cites the first line of one bug's function, with the wrong label, can be credited to
a neighbouring bug within 3 lines whose category it does match. In `invoicing/service.py` a coupon
finding at line 19 labelled "security" counts as catching the token-check bug (lines 14 to 16).
Findings usually cite the faulty line itself, where this can't happen, and the report lists which
bug each finding was credited to, so a case like this is visible. `tests/test_bench.py` pins it.

**Reported per run:** caught out of 15, labelled right, duplicates, unmatched, false alarms on the
clean codebase, and the cost, tokens and time per review.

The code is `review_agent/scoring.py`; `tests/test_scoring.py` pins every rule above.
