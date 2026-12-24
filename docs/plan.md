# Plan: revamp the Claude code review agent around a planted-bug evaluation

## What's there today (read, nothing changed)
- It's a scaffold, not a working agent: `CodeReviewAgent.ts` is empty, the CLI only answers `ping`, and there are no tests. 56 lines of TypeScript, 3 commits, last touched 16 January.
- The README and the site's Projects card both describe it as working. That's the first thing to fix: honesty before features.

## Decided (Agatha, 24 December 2026)
- Rebuild in **Python** instead of TypeScript. Only 56 lines would be lost, and it matches your identity as a Python backend engineer and tariff-rag's tooling (uv, pytest, make). The Claude Agent SDK has a Python version.

## Milestones (one branch, pull request and build log each, as in tariff-rag)
- **M0, honesty (today, small):** the README says "being rebuilt" with the plan, and the site card becomes status "building", with a summary of what it will do.
- **M1, the agent:** `review <path>` explores a repository with read-only tools (Read, Glob, Grep; it can't edit or run anything) and returns findings in a fixed JSON shape: file, lines, severity, category, evidence, fix. Tests use a fake Claude, so they're free and offline.
- **M2, the benchmark (no key needed):** three small Python codebases with about 15 planted bugs across correctness, security and performance, plus one clean codebase with no planted bugs to measure false alarms. A frozen answer key, guarded like tariff-rag's. A scorer matches findings to planted bugs by file, line range and category.
- **M3, the live run (after your billing is fixed):** each codebase reviewed three times, to show variation. Reports bugs caught out of 15, false alarms on the clean codebase, and cost and time per review. A spending cap per run. Defaults to a cheaper model, with one comparison run on the strongest model. You triage unmatched findings, marking each as either a real extra issue or a false alarm.
- **M4, show it:** an optional GitHub Action that reviews pull requests. The site card gets the measured result. An article: "I planted 15 bugs. Here's what my AI reviewer caught."

- **M5, a review UI** (Agatha's ask; it takes the paste-a-link-and-watch-a-card shape of the review queue you use with Roy, with more mature features). This is a small local web page served by the agent itself (FastAPI plus one page, no build step):
  - Paste a GitHub pull request link or a local repository path. Each review becomes a card with a live progress track: queued, reading, reviewing, checking, done.
  - Findings grouped by severity, with filters (severity, category, file). Each finding shows the file and lines, the evidence as a code excerpt, and the suggested fix.
  - Triage on each finding: real issue, false alarm or won't fix. Your marks are saved, and they feed the benchmark's false-alarm count.
  - The run's cost, tokens, model and time shown on every card. A spending cap that stops a review before it overruns.
  - History of past reviews. Export as Markdown, or post as a pull request comment once you approve it.
  - A benchmark tab: caught out of 15, false alarms, and the trend across runs and models.
  - Light and dark modes, the keyboard works throughout, and it's usable on a phone. A screenshot of it goes on the site card.

## Why it's least effort, most reward
- Small and AI-native: the SDK runs the agent loop, so the work is the tools, the output contract and the evaluation.
- It reuses your tariff-rag signature, honest measurement, so the two projects tell one story: AI you can check.

## Risks
- Every live result waits on billing, as tariff-rag does. M0–M2 don't need it.
- Matching findings to planted bugs is fuzzy. Rules are written before the first run, not tuned afterwards.
