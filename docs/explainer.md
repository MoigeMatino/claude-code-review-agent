# Second look (the Claude code review agent), explained

One page to understand the whole project: what it is, how it works, what's measured, what isn't
proven yet, and how to talk about it. Kept current as the project moves. Last updated
24 December 2026 (after #8, `make bench`).

## 1. The pitch

**One sentence:** an AI agent that reviews code the way a careful senior engineer reviews a pull
request, and a benchmark that shows how often it's right.

**For a non-technical listener:** code review catches mistakes before they reach users, but it's
slow and depends on who's reviewing. AI reviewers promise to help, but most can't tell you how
good they are. I built one that can: I hid 15 real bugs in small projects, wrote down where they
are before the AI looked, and count what it finds and what it wrongly flags.

**For an engineer:** a Python agent on the Claude Agent SDK with three read-only tools, a pre-tool
hook that confines it to the folder under review, JSON-schema output checked twice, and a cost cap.
Measured against a frozen benchmark: 15 planted bugs across three codebases plus one clean
codebase for false alarms, scored with rules fixed before the first run.

**Why it matters:** it's the same idea as my tariff assistant: AI you can check. A reviewer that
raises false alarms costs a team time and trust; one that misses bugs gives false comfort. Both
are measurable, so measure them.

## 2. How it works, in plain words

1. **You point it at a folder.** `review-agent path/to/project`. With `--changes` (the page's
   default), it asks git what your branch changes since it left main and starts with those files.
2. **It reads the code like a reviewer would.** It lists files, opens the ones that matter and
   searches for patterns. It can only read: it can't edit files or run commands.
3. **Every move is checked.** Before each tool call, a guard checks the path: inside the folder,
   and not a secrets file such as `.env`. Anything else is refused.
4. **It reports in a fixed shape.** Each problem has a file, a line, a severity, a category, what
   could happen to a user, why, and a fix, plus the fix as code when it's small and certain. It
   also names up to three things done well. Neither the strengths nor the fixes are scored. An answer in any other shape is rejected, not shown.
5. **It tells you what it cost.** Model, turns, tokens, cost and time, every review. It stops at
   a spending cap and says so.

6. **Or use the page.** `make serve` opens a page on your own computer: paste a folder, watch
   each step, then see whether you're ready and get walked through each problem on your own
   code, with the idea behind it. `make demo` does the same for free, with a scripted Claude in
   place of the real one.

**And how it's measured:**

1. **Planted bugs.** Three small codebases (invoicing, a backup tool, a report job) with 15 bugs
   I wrote on purpose, each proven by a test that makes it go wrong. A fourth codebase is clean.
2. **An answer key** says where each bug is. The agent can't read it.
3. **A scorer** matches findings to bugs: same file, line within 3. Rules fixed in advance.
4. **Frozen.** Fingerprints of the key and the code; a test fails if anyone edits them.
5. **One command runs it all.** `make bench` reviews every codebase three times, scores each
   review and writes a report. Without `--yes` it only prints what it would cost.

## 3. Key numbers

| What | Number | Note |
| --- | --- | --- |
| Planted bugs | 15 | correctness 4, security 5, reliability 3, performance 3 |
| Codebases | 4 | 3 with bugs, 1 clean |
| Tests | 298 | all against a fake Claude, so free |
| Cost cap per review | $0.50 | default, adjustable |
| Bugs caught | **not measured yet** | needs API billing (#10) |
| False alarms | **not measured yet** | needs API billing (#10) |

## 4. The decisions that matter, and their trade-offs

Full records in [DECISIONS.md](../DECISIONS.md).

- **Read-only, enforced by a hook.** Safer, but the agent can't run the tests to confirm a
  suspicion. A reviewer that could run code would find more, and could also do damage.
- **A schema, checked twice.** Every finding is usable and comparable; the cost is that an answer
  the model can't fit into the shape is lost rather than shown.
- **Sonnet by default.** Half Opus's price. The benchmark decides whether that's the right call.
- **Category reported, not required, in scoring.** Fairer to the agent on ambiguous bugs, but a
  finding can count as a catch while mislabelled. "Labelled right" is reported so that shows.
- **Small, purpose-built codebases.** A clean answer key, but they're smaller and tidier than real
  projects. Real pull requests (via the GitHub Action, #13) are the next test.

- **The page runs on your computer only.** It listens on 127.0.0.1, answers only requests
  addressed to localhost, and starts a review only from its own page. Simpler and safer than a
  hosted service, but nobody else can use it until there's a hosted version.
- **A demo with the real code around a scripted Claude.** Anyone can try the page free, and the
  guard and checks really run. The cost: the demo always shows the same sample review.
- **Code read now, not snapshotted.** The walk-through shows your code as it is on disk, so it
  stays current; if a line has moved since the review, the page says so instead of guessing.
- **Progress from absence, not from clicks.** "Getting better at" means a kind of problem stopped
  coming up in your last 3 branch reviews. Honest, but slow: it needs at least 5, and it can't
  tell learning from changes that simply touched different code.
- **Saving answers, with no score.** Your answers stay on your computer and can be queried, but
  nothing turns them into points: a score would reward clicking "Got it" rather than fixing.
- **Reviewing the branch, not the folder.** Cheaper and closer to a real pull request review, but
  a bug in code the branch didn't touch, and that the change doesn't affect, goes unmentioned.
- **The fix as code only when it's small and certain.** Fewer fixes shown as code, but the ones
  shown should be right; a wrong fix in code looks more trustworthy than a wrong sentence.
- **Lessons written by hand.** Five short ones, one per kind of problem, free and checked. Less
  specific than a lesson written for each finding, but never wrong or costly.

## 5. What is not proven yet

- **That it finds bugs.** No live review has run; everything is tested against a fake model.
- **That the guard refuses a real call.** The hook is tested with scripted input, not against the
  live CLI (#9).
- **The cost per review.** Estimated by the SDK, not yet observed.
- **That the fixes are right.** The fix as code is shown, never scored; nothing yet checks it works.
- **That 15 bugs are enough** to separate models. The spread across three runs (#10) will show.

## 6. What's next

The revamp is done (build log 18): the agent, the benchmark and the review page (#16 to #22,
#32, #36, #37, #46) are built and tested. Next, once billing is set up: the first live review
(#9), the benchmark runs (#10, #11) and triage (#12, #41). Then, with a measured result, the
GitHub Action, the number on the site and the article (#13 to #15). Demo recordings wait on
ffmpeg (#23); posting reviews as pull request comments is for later (#20). All tracked as GitHub
issues.

**Who the UI is for** ([`docs/product.md`](product.md)): developers without a senior engineer
nearby, just before they open a pull request. It reads like a kind senior colleague: what's good,
what to fix first and why, in plain words. It shows progress, not scores. Serious look, kind
voice.

## 7. Questions you could be asked

**How do you know your AI reviewer is any good?**
I planted 15 bugs, wrote down where they are before it ever ran, and count what it finds. A clean
codebase counts its false alarms. The rules and the key are frozen so I can't tune them after.

**How do you stop an agent doing damage?**
Least privilege: three read-only tools, a check before every call, refusals rather than prompts
when no one's watching, and no personal settings. I found one hole while building: a permission
callback never fires for reads inside the working folder, so the check moved to a pre-tool hook.

**Why not just ask the model if the code has bugs?**
That's what the agent does, but a single prompt sees only what you paste. The agent explores:
lists files, follows a function to where it's called, searches for a pattern. That's how a
human reviewer finds bugs that span files.

**What's a false alarm and why does it matter?**
A finding that isn't a real problem. Each one costs a reviewer minutes and some trust. A tool
with many false alarms gets ignored, including when it's right.

**Couldn't you make the score look better by changing the key?**
That's why it's frozen: fingerprints and a test. A real mistake can be fixed, visibly, with every
run re-scored.

**Why does a test suite against a fake model matter if the model is the point?**
The tests check my code: does it handle every way a run can end, refuse what it should, reject a
malformed answer? Those must work whatever the model does. The model's quality is a separate
question, answered by the benchmark.

**What stops a benchmark run from costing more than you expect?**
Two caps: one per review and one for the whole run, each review given no more than what's left.
And it does nothing by default: without `--yes` it prints the plan and the most it could spend.

**Why Python?**
It's what I build backends in, and the original TypeScript was a 56-line scaffold.

**What would you do with more time?**
Run it on real pull requests, compare models and effort levels, and let it run tests in a sandbox
to confirm what it suspects.

**Who is the UI for, and why decide that first?**
Developers without a senior engineer, just before a pull request. My first mockups looked like
GitHub because nothing said who they were for; deciding the user changed the voice, the layout
and even the agent's output.

**Why not gamify learning?**
Points reward clicking "Fixed it", not fixing, and those answers feed the false-alarm count. It
shows progress instead: problems that stopped coming up.

**Why would a page on localhost need protecting?**
Any website you visit can send requests to your own computer. Without checks, a malicious page
could start reviews that cost you money. So the server refuses requests not addressed to
localhost, requests from other origins, and anything but JSON, which browsers won't send
cross-site without asking first.

**Can the page show any file on my computer?**
No. It shows only lines from files the review cited, inside the reviewed folder, and only if the
agent's own guard would let the agent read them, so never a `.env` file.

## 8. Glossary

- **Agent:** a model that decides its own next step, here which file to read or search next, in
  a loop, until it's done.
- **Claude Agent SDK:** Anthropic's library that packages Claude Code (its agent loop and tools)
  for use in your own programs.
- **Tool:** an action the agent can take. Here only Read (open a file), Glob (list files by
  pattern) and Grep (search file contents).
- **Pre-tool hook:** code that runs before every tool call and can refuse it.
- **JSON schema:** a precise description of the shape an answer must have.
- **Planted bug:** a mistake written on purpose, with its location recorded, to test a reviewer.
- **Answer key:** the list of planted bugs and where they are.
- **False alarm:** a finding that isn't a real problem.
- **Triage:** a person deciding, for each unmatched finding, whether it's a real issue.
- **Fingerprint (SHA-256):** a short code computed from a file's exact contents; any change gives
  a different one.
- **N+1 query, SQL injection, tar slip, shell injection:** kinds of bug planted in the benchmark;
  see `bench/answer_key.json` for each one in plain words.

## 9. Where to find things

| Path | What |
| --- | --- |
| `review_agent/` | The agent, guard, schema, scorer, freeze and command line |
| `bench/` | The codebases, the answer key and its fingerprints |
| `tests/` | All tests; `fakes.py` is the fake Claude |
| `docs/product.md` | Who the UI is for, and the chosen design |
| `docs/plan.md` | The plan, milestone by milestone |
| `docs/scoring.md` | The scoring rules |
| `docs/build-log/` | The story, step by step |
| `DECISIONS.md` | Short decision records |
