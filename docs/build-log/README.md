# Build log

A step-by-step record of how this project is built: what was planned, what was done, why, and what
was learned. One entry per piece of work, oldest first.

How this differs from the other docs:

- [`DECISIONS.md`](../../DECISIONS.md) holds short records: "we chose X because Y, and rejected Z".
  The build log tells the story behind them, including the mistakes.
- [`docs/explainer.md`](../explainer.md) explains the whole project on one page: start there.
- [`docs/product.md`](../product.md) says who the UI is for; [`docs/plan.md`](../plan.md) is the plan; [`docs/scoring.md`](../scoring.md) the scoring rules.

Each entry opens with **In plain words** (one paragraph for someone non-technical) and ends with
**Questions you could be asked** (likely interview or stakeholder questions, with short answers).
In between: the plan, what was done, how it works, how it was checked, and what was learned.

| # | Entry | Issue | What it covers |
| --- | --- | --- | --- |
| 00 | [An honest starting point](00-honest-start.md) | M0 | The README claimed a working agent; the repo was a scaffold. Status first, then the plan |
| 01 | [The agent, read-only and checked](01-the-agent.md) | M1 | The Python agent: three read-only tools, a guard on every call, a schema, a cost cap, 52 tests |
| 02 | [The benchmark codebases](02-benchmark-codebases.md) | #5 | Four codebases, 15 planted bugs (each proven), one clean codebase, the answer key |
| 03 | [The scorer](03-scorer.md) | #7 | Rules for matching findings to bugs, fixed before any run; why category isn't required |
| 04 | [The answer key is frozen](04-freeze-the-key.md) | #6 | Fingerprints of the key and the code; a guard seen failing before it was trusted |
| 05 | [`make bench`](05-make-bench.md) | #8 | One command: reviews, scores, reports; two spending caps; dry run by default; a scoring edge found |
| 06 | [Who it's for, before what it looks like](06-who-its-for.md) | #30 | Mockups that looked like GitHub; the audience decided first; five design rounds; no gamification |
| 07 | [What could happen, and what was done well](07-impact-and-strengths.md) | #31 | Findings say what could happen to a user; up to three strengths, never scored; old-shape answers refused |
| 08 | [The review page, and a demo you can try](08-review-page.md) | #16 | `make serve` and `make demo`: live steps, a ready check and a walk-through, localhost only, protected from other sites |
| 09 | [The walk-through on your code](09-code-and-lessons.md) | #17 | The lines around each problem, read from disk under the guard's rules; "the idea behind it", one lesson per category |
| 10 | [Try this instead: the fix as code](10-fix-as-code.md) | #36 | The fix as code when it's small and certain, old lines from disk above the new ones; never scored |
| 11 | [Review the change, not the folder](11-review-the-branch.md) | #37 | Read-only git finds what the branch changes; the agent starts there; the page says so first |
| 12 | [Your answers, saved](12-saved-answers.md) | #18 | Reviews and answers in one SQLite file on your computer; `make demo-db` to look inside |
| 13 | [What you're getting better at](13-getting-better.md) | #32 | A "Your progress" page: kinds of problem that stopped coming up in your branch reviews; no scores |
| 14 | [Your recent reviews, and the review as a checklist](14-history-and-checklist.md) | #19 | Reopen saved reviews; copy any as a Markdown checklist; a stopped review says so everywhere |
| 15 | [How much should you trust me?](15-how-far-to-trust.md) | #21 | The benchmark in plain words, from its report files exactly; "not measured yet" until a run exists |
| 16 | [The name: second look](16-second-look.md) | #46 | The product is called "second look"; commands, package and repo keep their names |
| 17 | [Keyboard, both themes, phones](17-keyboard-themes-phone.md) | #22 | G, L, N and Esc in the walk-through; every text colour tested at 4.5:1 in both themes |
| 18 | [The revamp, done](18-revamp-done.md) | — | What's built, what waits on billing (#9 to #15, #41) or ffmpeg (#23), and #20 for later |
| 19 | [The public demo, with no server](19-public-demo.md) | #50 | The demo's answers recorded from the real server and replayed in the page; static on Vercel; no key, nothing to wake |
| 20 | [A one-minute video](20-demo-video.md) | #23 | `make video`: Chrome walks the live demo while ffmpeg records; labelled as the scripted demo |
