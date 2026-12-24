# 01: The agent, read-only and checked

Date: 2026-12-24. Milestone 1 of the [plan](../plan.md).

## In plain words

The review agent now exists, in Python. You point it at a folder; it reads the code with three
read-only tools and returns a list of problems, each with a file, a line, how serious it is and a
fix, plus what the review cost. It can't change anything, can't look outside that folder and never
reads secrets files. It's tested against a fake Claude, so the tests cost nothing; it hasn't
reviewed real code yet, because that needs API billing.

## Plan

Rebuild in Python on the Claude Agent SDK (approved 24 December). Read-only tools, findings in a
fixed shape, a cost cap, and tests that don't need a key.

## What was done

- `review_agent/`: the agent (`agent.py`), the path guard (`guard.py`), the findings schema and its
  check (`findings.py`), the instructions (`prompt.py`) and the `review-agent` command (`cli.py`).
- The TypeScript scaffold removed (it was a CLI that answered `ping`).
- 52 tests, `make check`, and CI on every pull request.
- README rewritten for what exists now. The old one described a design, not a program.

## How it works

The SDK runs Claude Code as the agent's engine. Four settings keep it narrow:

1. `tools=["Read", "Glob", "Grep"]`: the only tools that exist for it.
2. A **pre-tool hook** checks every call, refusing paths outside the folder and secrets files.
   My first version used the permission callback instead, but Claude Code doesn't ask permission
   to read files inside the working folder, so a `.env` there would never have been checked. A
   hook runs before every call, whatever the permission rules say.
3. `permission_mode="dontAsk"`: anything not approved is refused, never left waiting for a person.
4. `setting_sources=[]`: my own Claude settings don't leak into a review.

The answer has to match a JSON schema. The SDK enforces it, and `parse_review` checks it again,
field by field, because that's the line the rest of the code trusts. Running out of budget or
turns, a refusal, or a crash each come back as a status with a reason, never as an empty review
that looks clean.

## How it was checked

`make check`: ruff (lint and format) and 52 tests. The fake Claude (`tests/fakes.py`) replays
scripted messages, so the tests cover the happy path, every way a run can stop, the guard
(including a symlink pointing outside the folder) and the command line.

**Not yet checked:** a review against the live model, and the hook refusing a real call. Both
wait on billing (milestone 3).

## Learnings

1. **"Allowed tools" isn't "only these tools".** In the SDK, `allowed_tools` means "approved
   without asking", not "the only ones available". `tools` sets what exists.
2. **Check the gate is on the path.** A permission callback only runs when something asks for
   permission. Reading inside the working folder never asks.

## Questions you could be asked

- **How do you stop an agent from doing damage?** Give it only the tools it needs (read-only),
  check every call before it runs, and refuse rather than ask when no one is watching.
- **Why test against a fake model?** The tests are about my code: does it handle every way a run
  can end? A fake makes those cases repeatable and free. Whether the model reviews well is a
  separate question, answered by the benchmark.
- **Why Sonnet by default?** It's half Opus's price. The benchmark will show whether Opus catches
  enough more to be worth it.
