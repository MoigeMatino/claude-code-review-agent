# Second look

A second pair of eyes before you open a pull request. It started as the Claude code review agent,
which is still the commands' name (`review-agent`, `make demo`).

An AI agent that reviews a codebase the way a careful senior engineer reviews a pull request,
and returns findings in a fixed shape: file, line, severity, what goes wrong, and a fix.

> **Status, 28 December 2026: built and tested; not yet measured.** The agent, the benchmark that
> will measure it (15 bugs planted on purpose, scored by rules fixed in advance) and the review
> page are done, with 311 tests against a fake Claude. It hasn't reviewed code with the live model
> yet: that waits on API billing, and so do its numbers. Until then the page says "not measured
> yet" rather than show a number it doesn't have.
> [Explainer](docs/explainer.md) · [Who it's for](docs/product.md) · [Plan](docs/plan.md) · [Build log](docs/build-log/) ·
> [Decisions](DECISIONS.md)

**[Try the live demo](https://a-second-look.vercel.app)** · [watch the video](docs/demo/second-look-demo.mp4) (one minute)

![second look's public demo: a review, the walk-through on the code, and the progress and trust pages](docs/demo/second-look-demo.gif)

*Recorded from the public demo, a scripted Claude, as its badge says. Re-record with `make video`.*

## Contents

- [What it does](#what-it-does)
- [Run it](#run-it)
- [Try it online](#try-it-online)
- [The review page](#the-review-page)
- [The benchmark](#the-benchmark)
- [Tests](#tests)
- [The benchmark is frozen](#the-benchmark-is-frozen)
- [Layout](#layout)

## What it does

```
$ review-agent path/to/project
  … list **/*.py
  … read shop/cart.py
  … search for 'apply_discount'
One real bug in the discount code.

What's good:
  + Prices are kept in whole cents in shop/money.py, so totals never drift.

[high] shop/cart.py:42  Discount applied twice  (correctness, high confidence)
    What could happen: Customers get the discount twice and pay too little.
    Why: apply_discount runs in both add() and total().
    Fix: Apply it once, in total().
    Try this instead (line 42):
      |         return self.subtotal()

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
uv run review-agent path/to/project [--changes] [--base main] [--focus security] [--max-cost 0.25] [--model claude-opus-5-6] [--json]
```

`--changes` reviews only what the checked-out branch changes since it left `main` (or `--base`),
uncommitted and new files included. Without it, the whole folder is reviewed.

Built on the [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk) for Python, which
brings its own Claude Code engine. The default model is Claude Sonnet 5.6; the benchmark will
show whether Opus earns its higher price.

## Try it online

The demo is hosted: a scripted Claude reviewing a sample codebase. Its answers were recorded from
the real server (`make recording`) and the page replays them, so there's no server behind it: it
loads instantly and can't spend or read anything. How and why: build log 19.

**Try it: https://a-second-look.vercel.app.** The video at the top is recorded from it by
`make video` (build log 20): an MP4 for the site, and a GIF, because GitHub plays a GIF in a README
but not an MP4.

## The review page

```
make demo    # try it free: a scripted Claude, no API key, no cost
make serve   # real reviews; each stops at the cap you set on the page
```

Then open http://127.0.0.1:8765. Paste a folder, set the cap, and watch each step as it happens.
If the folder is on a git branch, it offers to review just what the branch changes.
The result opens with the answer ("Almost ready. Two things first."), then walks you through each
problem one at a time, on your own code: what could happen, why, how to fix it, and the idea
behind it. It runs on this computer only. Who it's for and why it looks this way:
[docs/product.md](docs/product.md).

"How far to trust me" (top right) shows the benchmark's results exactly as its reports record them.
Until the first live run, it says "Not measured yet" rather than show a number it doesn't have.

Your recent reviews are listed on the start page and open again as you left them. Any review copies
as a Markdown checklist, to work through or paste into a pull request description. A review stopped
by your cap says so everywhere, never "nothing to fix".

Finished reviews and your answers are saved in a SQLite file on this computer. `make demo-db`
(or `make db` for real reviews) opens it at a SQL prompt; [docs/data.md](docs/data.md) has the
tables and questions to ask them. `--no-save` saves nothing.

After five reviews of your branches, "Your progress" (top right, or `/progress`) says what you're
getting better at: kinds of problem that came up before and haven't since. No scores. `make demo-history` writes a made-up
history into the demo's file so you can see it.

On a keyboard, the walk-through takes single keys: **G** got it, **L** later, **N** not a problem
here, **Esc** back to the overview. Every control can be reached with Tab and shows where focus
is. It follows your system's light or dark setting, and every text colour passes the 4.5:1
contrast check in both (a test reads the page's own colours).

![What you're getting better at](docs/design/serve-demo-progress.png)

![The review page in demo mode](docs/design/serve-demo-light.png)

## The benchmark

```
make bench                      # prints the plan and the most it could cost; runs nothing
make bench ARGS="--yes"         # reviews every codebase 3 times, scores them, writes reports/
```

Caps: $0.50 per review and $5.00 for the whole run by default (`--max-cost`, `--max-cost-total`);
`--runs` and `--model` too. It refuses to run if the frozen benchmark has changed. A review that
doesn't finish is reported as unfinished, never scored as "found nothing". The report (Markdown
and JSON) gives caught out of 15, labelled right, false alarms, unmatched findings for triage,
duplicates, cost and time per run, and how many runs caught each bug.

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
| `review_agent/scoring.py` | Matches findings to planted bugs ([rules](docs/scoring.md)) |
| `review_agent/bench.py` | `make bench`: runs, scores and reports the benchmark |
| `review_agent/freeze.py` | Fingerprints of the frozen benchmark |
| `review_agent/web/` | `make serve`: the review page and its server |
| `review_agent/demo.py` | `make demo`: the scripted Claude behind demo mode |
| `review_agent/checklist.py` | A review as a Markdown checklist; the groups the page uses too |
| `review_agent/trust.py` | "How far to trust me": the benchmark reports in plain words, or "not measured yet" |
| `review_agent/progress.py` | What you're getting better at, from the saved branch reviews |
| `review_agent/sample_history.py` | A made-up history for the demo (`make demo-history`) |
| `review_agent/store.py` | Saved reviews and answers: one SQLite file on this computer |
| `review_agent/changes.py` | What a branch changes, from read-only git that can't run the repository's programs |
| `review_agent/lessons.py` | "The idea behind it": one short lesson per kind of problem |
| `bench/` | The benchmark: four codebases, 15 planted bugs, the answer key ([guide](bench/README.md)) |
| `tests/` | Tests, with the fake Claude in `tests/fakes.py` |
| `docs/` | The plan and the build log |
