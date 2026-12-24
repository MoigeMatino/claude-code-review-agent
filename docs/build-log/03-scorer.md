# 03: The scorer, with its rules fixed first

Date: 2026-12-24. Closes #7.

## In plain words

The benchmark needs a fair referee: a way to decide whether something the agent reported is one of
the bugs I planted. Those rules are now written down and tested, before the agent has reviewed
anything, so they can't be bent to flatter a result.

## Plan

Issue #7 proposed matching on file, line and category. While writing the rules I changed one: the
category is reported, not required (see below).

## What was done

- `review_agent/scoring.py`: loads the answer key, scores one codebase's findings, adds up totals.
- `docs/scoring.md`: the rules in plain words.
- `tests/test_scoring.py`: 19 tests pinning each rule, including neighbouring bugs, duplicates,
  the clean codebase and path spellings (`./x.py`, absolute paths, Windows separators).

## Why the category isn't required

Several planted bugs sit on the line between two categories: a crash on an empty log is
reliability or correctness; a retry loop that never stops is reliability or performance. Requiring
the label to match would score the agent on vocabulary. "Labelled right" is still counted, so a
reviewer that finds bugs but files them oddly shows up.

## How it was checked

`make check`: 71 pass. One test failed on the first run, and it was the test that was wrong: a
finding on line 28 labelled "reliability" went to the empty-log bug on line 27 rather than the
mean bug on line 28, because the empty-log bug's category agrees. That's the rule as written;
the expectation was fixed, not the rule.

## Learnings

1. **Write the referee before the game.** Every choice here (tolerance, labels, duplicates) could
   move the score by several points. Fixed in advance, they can't be tuned to the result.
2. **Unmatched isn't wrong.** The agent may find a real problem I didn't plant. Those go to a
   person, not straight into the false-alarm count.

## Questions you could be asked

- **Why a tolerance of 3 lines?** Models often cite the line where a function starts or where the
  bad value is used, a line or two from the planted line. Three is enough for that, small enough
  that a finding on unrelated code doesn't count.
- **Could the agent game this by reporting everything?** On the clean codebase every finding is a
  false alarm, and elsewhere unmatched findings are triaged by a person. Spraying findings would
  show up in both.
