# 05: `make bench`

Date: 2026-12-24. Closes #8.

## In plain words

The benchmark can now run with one command: it has the agent review every test codebase three
times, scores each review against the planted bugs, and writes a report. Because this is the first
thing that will spend money, by default it only says what it would do and the most it could cost;
it runs only when told `--yes`, and stops at a spending cap.

## Plan

Issue #8: one command, every run measured the same way; a report in Markdown and JSON; a total cap.

## What was done

- `review_agent/bench.py` and the `review-agent-bench` command (`make bench`):
  - reviews each of the four codebases `--runs` times (default 3);
  - scores each finished review with the frozen rules;
  - writes `reports/bench-<time>-<model>.md` and `.json`.
- **Two caps:** per review (`--max-cost`, $0.50) and per run (`--max-cost-total`, $5.00). Each
  review gets no more than what's left; once the total is reached, the rest are marked "skipped".
- **Dry run by default.** Without `--yes` it prints, for example: "12 reviews (3 run(s) of each
  codebase) on claude-sonnet-5-6; at most $5.00".
- **Refuses a changed benchmark**: if the fingerprints don't match `frozen.json`, it stops.
- **The report:**
  - per run: caught out of 15, labelled right, false alarms, unmatched, duplicates, unfinished,
    cost and time;
  - per bug: how many runs caught it;
  - every unfinished review and why, and every unmatched finding, listed for triage.
  The JSON also records the commit, the fingerprints and every finding.
- 9 tests, with a fake review standing in for the agent.

## How it was checked

`make check`: 107 pass. The dry run printed the plan and ran nothing.

## A scoring edge, found by a test

A test I wrote expected a mislabelled coupon finding to count as a catch of the coupon bug. It was
credited to the token-check bug instead. The finding cited line 19, the first line of the coupon
function and within 3 lines of the token check (lines 14 to 16), and it was labelled "security",
the token bug's category. The scorer tries category before distance, so the neighbour won.

That's the rule as fixed in `docs/scoring.md`, so the rule stays. Changing it now, even before any
live run, would mean changing it because a test surprised me. Instead:
- it's written into the rules as a known edge;
- a test pins it;
- the report shows which bug each finding was credited to, so a case like this is visible;
- the other tests cite each bug's faulty line, as a real reviewer would.

A second surprise was my own: a text replacement in the test file silently didn't apply (the
formatter had reflowed the code), so the first rerun tested the old helper. The failing run
showed it.

## Learnings

1. **Expensive commands should do nothing by default.** A dry run that prints the worst-case cost
   makes spending money a decision, not an accident.
2. **Every scoring rule has edges.** The honest response is to find them before the first run and
   publish them, not to retune the rule when one bites.

## Questions you could be asked

- **Why not retry reviews that don't finish?** Retrying costs more and hides how often the agent
  fails. The failure rate is a result in its own right.
- **Could the per-review cap be exceeded?** The SDK's cost is an estimate, checked as the review
  runs, so one review can go a little over. The total cap is checked before each review, which
  bounds the damage to one review's overshoot.
- **What's in the JSON that isn't in the Markdown?** Every finding in full, the commit and the
  fingerprints, so any run can be re-scored or audited later.
