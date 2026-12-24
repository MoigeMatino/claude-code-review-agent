# Claude code review agent

An AI agent that reviews a codebase the way a careful senior engineer reviews a pull request,
and returns findings in a fixed shape: file, line, severity, what goes wrong, and a fix.

> **Status, 24 December 2026: being rebuilt in Python.** The agent and its tests are in place
> (milestone 1). It hasn't reviewed real code against the live model yet: that waits on API
> billing, and so do its numbers. Next is the benchmark that will measure it: small codebases with
> bugs planted on purpose, scored for what it catches and what it gets wrong.
> [Explainer](docs/explainer.md) · [Plan](docs/plan.md) · [Build log](docs/build-log/) ·
> [Decisions](DECISIONS.md)

## What it does

```
$ review-agent path/to/project
  … list **/*.py
  … read shop/cart.py
  … search for 'apply_discount'
One real bug in the discount code.

[high] shop/cart.py:42  Discount applied twice  (correctness, high confidence)
    apply_discount runs in both add() and total().
    Fix: Apply it once, in total().

claude-sonnet-5-6 · 6 turns · $0.0123 · 8.4s
```

(The shape of the output, from the tests. Real reviews come with milestone 3.)

- **Read-only.** The agent has three tools: Read, Glob and Grep. It can't edit files or run
  commands.
- **Stays inside the project.** A check runs before every tool call and refuses paths outside the
  folder under review, and secrets files such as `.env`, even inside it.
- **Checked output.** The answer must match a JSON schema; anything else is reported as
  `invalid_output`, never shown as a review.
- **A cost cap.** Each review stops at `--max-cost` (default $0.50) and says so. Every result
  reports its model, turns, tokens, cost and time.
- **Ignores personal settings.** Your own Claude settings and instructions don't leak into a
  review.

Exit codes: 0 no findings, 1 findings, 2 the review didn't finish. So it can gate a CI job.

## Run it

```
make install
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run review-agent path/to/project [--focus security] [--max-cost 0.25] [--model claude-opus-5-6] [--json]
```

Built on the [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk) for Python, which
brings its own Claude Code engine. The default model is Claude Sonnet 5.6; the benchmark will
show whether Opus earns its higher price.

## Tests

`make check` runs the linter and the tests. The tests use a fake Claude, so they need no key and
cost nothing: they cover the schema checks, the path guard, the cost cap and turn limit, refusals,
crashes and the command line.

## The benchmark is frozen

The answer key and the codebases it points at are fingerprinted (`bench/frozen.json`), and a test
fails if either changes. The scoring rules ([docs/scoring.md](docs/scoring.md)) were fixed before
any live run. Results are reported as they come out.

## Layout

| Path | What it is |
| --- | --- |
| `review_agent/agent.py` | Runs a review: options, the guard hook, the result with its cost |
| `review_agent/guard.py` | What the agent may read |
| `review_agent/findings.py` | The findings schema and the check on the model's answer |
| `review_agent/prompt.py` | The instructions the agent works from |
| `review_agent/cli.py` | `review-agent` |
| `bench/` | The benchmark: four codebases, 15 planted bugs, the answer key ([guide](bench/README.md)) |
| `tests/` | Tests, with the fake Claude in `tests/fakes.py` |
| `docs/` | The plan and the build log |
