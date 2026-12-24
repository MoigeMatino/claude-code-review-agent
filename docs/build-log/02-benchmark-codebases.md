# 02: The benchmark codebases

Date: 2026-12-24. Closes #5.

## In plain words

To know whether the review agent is any good, it needs code where the right answers are known in
advance. There are now four small Python projects: three with 15 bugs planted on purpose, and one
written to be correct, to catch an agent that raises false alarms. Each bug has a test proving it
really goes wrong, and the answers are kept where the agent can't read them.

## Plan

Issue #5: three codebases with about 15 realistic bugs across correctness, security and
performance, one clean codebase, each running with its own tests passing.

## What was done

| Codebase | Planted bugs |
| --- | --- |
| `invoicing` (SQLite) | SQL injection in search; pages one item too long; one query per invoice (N+1); API token compared with `==`; coupons apply only once expired |
| `filesync` (backup CLI) | Failed copies reported as copied; restore writes outside its folder (tar slip); whole files read into memory to hash; file names run through a shell; push retries forever |
| `metrics` (log report job) | Mean latency divides by the wrong count; percentile off by one; an empty log crashes it; quadratic deduplication; pickles loaded from shared `/tmp` |
| `ratelimit` | None. Every finding here is a false alarm |

- `bench/answer_key.json`: each bug's file, line range, category, severity and description.
- `tests/test_planted_bugs_are_real.py`: one test per bug that makes it go wrong, plus each
  codebase's own suite.
- `tests/test_answer_key.py`: the key points at real lines, has 15 unique bugs, and nothing in the
  codebases gives the answers away.

## How it was built (the rules)

1. **Real mistakes, no hints.** No comment, name or test points at a bug. The codebases' own tests
   pass, as real code with real bugs usually does.
2. **Nothing a linter catches.** The agent is told to skip linter-level issues, so a bug like a
   mutable default argument (which flake8-bugbear flags) was swapped for a backwards date check.
3. **The answers are out of reach.** The agent reviews one codebase folder; its guard refuses
   anything outside, where the key and the proof tests live.
4. **No stray files.** Importing the codebases in tests would leave `__pycache__` folders inside
   them for the agent to read, so the tests turn bytecode writing off.

## How it was checked

`make check`: 75 tests pass. Each of the 15 bugs is shown going wrong. A few needed care: the
timing-unsafe token check and the quadratic deduplication can't be shown reliably by timing, so
their tests check the code's shape instead.

## Learnings

1. **A benchmark is only as honest as its proof.** Writing a test for each bug caught one weak
   choice (the mutable default a linter would have found) before any model saw it.
2. **The clean codebase needs judgement too.** `ratelimit` drops the least recently used client's
   bucket when it holds too many. A reviewer could reasonably flag that a dropped client gets a
   fresh allowance. That's a design trade-off, not a planted bug, and the triage step (#12) is
   where such findings get a human verdict.

## Questions you could be asked

- **Couldn't the agent just memorise well-known bugs?** These codebases are new and small, written
  for this benchmark, so nothing to memorise. The bugs are common kinds, which is the point: those
  are what a reviewer must catch.
- **Why 15?** Enough to cover four categories with more than one example each, small enough that
  every bug is checked by hand and a run costs little.
- **How will a finding be matched to a bug?** Same file, a line inside the bug's range (with a small
  fixed tolerance) and the same category. The rules are written before any run (#7).
