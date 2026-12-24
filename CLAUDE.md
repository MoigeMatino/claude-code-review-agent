# CLAUDE.md

Project rules for Claude Code. Read this before doing anything in this repo.

## What this is

An AI agent that reviews code the way a senior engineer reviews a pull request, measured against a
benchmark of bugs planted on purpose. A portfolio project: honest results matter more than good
ones.

## Commands

- `make install` sets up the environment with uv.
- `make check` runs lint and tests. Run it before saying any task is done.

## Hard rules

- Never read, print or log the contents of `.env` or any API key.
- **The benchmark is frozen.** Never edit `bench/answer_key.json`, anything under
  `bench/codebases/`, or `bench/frozen.json` to make a test or a score come out differently. If
  `tests/test_frozen.py` fails, something under `bench/` changed: undo it or report it. A real
  change (a mistake in the key) needs the owner's approval, its reason in the build log, a new
  `frozen.json` in the same commit, and every earlier run re-scored.
- The scoring rules in `docs/scoring.md` are fixed. The same approval rule applies.
- Never put the answers where the agent can read them: nothing under `bench/codebases/` may hint at
  a planted bug.
- Live runs cost money: never start one without the owner's go-ahead and a spending cap.
- Do not add dependencies without asking first.
- One issue at a time: a branch per issue (`issue-<n>-<slug>`) from a fresh `main`, never on top
  of another open pull request; a pull request into `main` with `Closes #n`. CI must pass. The
  owner merges. No Claude attribution in commits or pull requests.
- Document each piece of work in `docs/build-log/`: "In plain words" first, "Questions you could be
  asked" last, and add it to the index in `docs/build-log/README.md`. Record each real choice in
  `DECISIONS.md` (chosen, rejected, why), and keep `docs/explainer.md` current: the owner studies
  from it for interviews and pitches.
