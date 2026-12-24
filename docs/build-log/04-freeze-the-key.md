# 04: The answer key is frozen

Date: 2026-12-24. Closes #6.

## In plain words

The answer key lists the bugs I planted and where they are. If it could be edited after a run, a
disappointing score could be "fixed" by changing the answers. Now the key, and the code it points
at, are fingerprinted, and the tests fail if either changes.

## Plan

Issue #6: pin the key's fingerprint so any edit fails CI; write the rule down.

## What was done

- `review_agent/freeze.py`: a SHA-256 fingerprint of the key, and one over every codebase file
  (path and contents, in a fixed order, ignoring Python's cache files).
- `bench/frozen.json`: the fingerprints, the date and the reason.
- `tests/test_frozen.py`: fails if either fingerprint changes.
- The rule in the README, `bench/README.md` and a new `CLAUDE.md` for this repo (as tariff-rag
  has), so any Claude session working here follows it too.

## Why freeze the code as well as the key

The key says "lines 79 to 81 of store.py". Edit store.py and those lines point somewhere else, or a
bug disappears, and the key is wrong without anyone touching it. So both are frozen together.

## How it was checked

`make check`: 98 pass. Then a real test of the guard: I removed a planted bug from the invoicing
code and widened one bug's line range in the key. Both freeze tests failed, one each, and passed
again once the edits were undone.

## Learnings

1. **A guard you haven't seen fail isn't a guard yet.** The tests passing proved nothing until an
   edit made them fail.
2. **Undo carefully.** Reverting the test edits with `git checkout` also reverted a note I'd added
   to the key before freezing it, and the key test failed, which is the guard working on me.

## Questions you could be asked

- **Can't you just update frozen.json too?** Yes, and the rule says when: a real mistake in the
  key, with the owner's approval, its reason in the build log and every run re-scored. The point
  is that a change is visible and explained, never quiet.
- **Why fingerprints instead of making the files read-only?** Read-only bits don't survive git.
  A test runs in CI on every pull request, so a change can't slip through unnoticed.
