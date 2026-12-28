# Decisions

One entry per decision: what was chosen, what was rejected, and why. Newest last. The
[build log](docs/build-log/) tells the story behind each.

## 001. Rebuild in Python, not TypeScript

Status: accepted (24 December 2026)

The TypeScript version was 56 lines: an empty agent class and a CLI that answered `ping`. Python
is the language I build backends in, it matches tariff-rag's tooling (uv, pytest, make), and the
Claude Agent SDK has a Python version. Little was lost by switching.

## 002. Build on the Claude Agent SDK

Status: accepted

The SDK is Claude Code as a library: the agent loop, file tools, permissions, hooks, cost limits and
structured output come with it. The work left is the part that matters here: what the agent may
touch, what it must return, and how it's measured.

Rejected: writing my own tool loop on the Messages API. More code to own, and Read, Glob and Grep
would have to be rebuilt. Rejected: Managed Agents (Anthropic-hosted). The agent reads local code,
and a hosted sandbox would mean uploading it.

## 003. Read-only, enforced by a hook on every tool call

Status: accepted

The agent gets three tools (`tools=["Read", "Glob", "Grep"]`). A pre-tool hook checks every call
and refuses paths outside the folder under review and secrets files such as `.env`.
`permission_mode="dontAsk"` refuses anything not approved instead of waiting for a person, and
`setting_sources=[]` keeps my own Claude settings out of reviews.

Rejected: a permission callback (`can_use_tool`). Claude Code doesn't ask permission to read
inside its working folder, so the callback would never see a read of `.env` there. Found while
building, before it shipped.

## 004. The answer must match a schema, checked twice

Status: accepted

Findings come back as JSON matching `REVIEW_SCHEMA` (file, line, severity, category, explanation,
fix, confidence). The SDK enforces it, and `parse_review` checks it again field by field, because
that's the line the rest of the code trusts. Out of budget, out of turns, a refusal or a crash each
return a status with a reason, never an empty review that looks clean.

## 005. Sonnet by default, with a cost cap

Status: accepted, to be tested by the benchmark

Claude Sonnet 5.6 costs half what Opus 5.6 does. Each review stops at `--max-cost` (default $0.50)
and says so. One benchmark run on Opus (#11) will show whether it catches enough more to be the
default.

## 006. Measure against planted bugs, including a clean codebase

Status: accepted

An agent's own description of its review proves nothing. Three small codebases hold 15 bugs
planted on purpose (correctness, security, reliability, performance), each proven by a test that
makes it go wrong. A fourth codebase is clean, so false alarms are counted too. Standard library
only, so they run anywhere.

Rejected: reviewing real open-source pull requests. There's no answer key, so no score.

## 007. A catch is file plus line; category is reported, not required

Status: accepted (issue #7)

A finding catches a bug when it names the same file and a line within 3 of the bug's range.
Whether the category matches is counted as "labelled right". Several bugs fairly fit two
categories, and requiring the label would score vocabulary instead of bug-finding. Rules in
[docs/scoring.md](docs/scoring.md).

## 008. Freeze the key and the code it points at

Status: accepted (issue #6)

`bench/frozen.json` holds SHA-256 fingerprints of the answer key and of every codebase file;
`tests/test_frozen.py` fails if either changes. The key's line numbers depend on the code, so both
are frozen. A real mistake can be fixed, with approval, a reason in the build log, and every
earlier run re-scored.

## 009. Test against a fake Claude

Status: accepted

The tests replay scripted SDK messages (`tests/fakes.py`), so they're free, fast and repeatable,
and cover every way a run can end. They test my code, not the model: how well the model reviews is
the benchmark's question.

## 010. The benchmark runs nothing unless told to, and never scores an unfinished review

Status: accepted (issue #8)

`make bench` prints the plan and the most it could cost; only `--yes` runs it. Two caps: per review
and for the whole run, each review given no more than what's left. It refuses to run if the frozen
benchmark changed. A review stopped by a cap, a turn limit, a refusal or a crash is reported as
unfinished: scoring it as "found nothing" would understate the agent and hide the failure.

Rejected: retrying unfinished reviews automatically. A retry spends more money, and the failure
rate is itself a result worth reporting.

## 011. The review UI is for developers without a senior engineer, before they open a pull request

Status: accepted (issue #30)

Who it's for decides what it says and shows, so it was decided before any screen was built: a
developer with no senior engineer nearby, checking their own work just before opening a pull
request. So the UI leads with a short letter, groups notes by what to do, explains each problem in
plain words and shows progress, not scores. The look is serious (IBM Plex Sans, its own colours)
and the voice is kind. Details in [`docs/product.md`](docs/product.md).

Rejected: designing for a hiring manager (an exhibit, not a tool) or a team lead's triage queue
(the screens GitHub already has); gamification (points reward the click, not the fix, and the
answers feed the false-alarm count).

## 012. Findings say what could happen to a user; reviews name what was done well, unscored

Status: accepted (issue #31)

For a developer without a senior engineer (decision 011), "what's wrong in the code" isn't enough:
each finding now says what could happen to someone using the app (`impact`), and each review names
up to three specific strengths. Both are required in the schema, so an answer in the old shape is
refused. Strengths never reach the scorer, so the frozen benchmark and its rules are unchanged.
Done before the first live run, so the benchmark measures the prompt people will actually use.

Rejected: making strengths optional (an empty list already says "nothing stood out", and a
missing field would hide an old or broken answer); scoring strengths (nothing to check them
against, and praise isn't what the benchmark measures).

## 013. The review page runs on this computer only, with a free demo mode

Status: accepted (issue #16)

`make serve` is FastAPI and uvicorn (approved) serving one plain HTML page, no build step. It
listens on 127.0.0.1, accepts only requests addressed to localhost (against DNS rebinding), and
starts a review only from a JSON request with no foreign Origin, so another website can't start a
paid review. Progress streams as server-sent events: one direction is all it needs.

`make demo` runs the real `review()` with a scripted Claude: the real guard checks each scripted
call, and the sample answer goes through the real parser. The page says it's a demo, and every
demo review returns the same sample.

Rejected: a hosted page (it would need accounts and someone else's code on our server); a
JavaScript framework (one page doesn't need a build step); a demo that skips the real code (it
would show a page, not the product).

## 014. The review page is a ready check, then a walk-through, in the reviewer's voice

Status: accepted (issue #16)

The page answers the person's question first: "Almost ready. Two things first." Below, the problems
are grouped by what to do, with what was done well beside them. "Walk me through it" opens one
problem at a time, introduced by the reviewer, with what could happen, why, how to fix it and
where; the answers are "Got it, next", "Later" and "Not a problem here" (kept on the page until #18).
It ends with what's left and "run me again to check them". Type and colours stay G1.

Chosen by the owner after three rounds (build log 08). Rejected: a list of cards (generic); a
checklist rail (it read as a report card); notes in the margin of the code (every problem on screen
at once); a printed report (too much); a chat with the reviewer (each question a paid call, it
looks like every AI chat, and models cave when pushed back on). The reviewer's voice keeps the
warmth of the chat at no extra cost.

## 015. The page shows code only from cited files, read now, under the guard's rules

Status: accepted (issue #17)

The walk-through shows the lines around each problem. The server reads them from disk when asked,
only for a finished review, only from files that review cited, and only if the agent's own guard
would allow reading them (inside the folder, never a secrets file). `around` is capped at 200 lines
either side; files over 1 MB aren't shown. A line that no longer exists is refused, not guessed.

Each finding ends with "The idea behind it": one hand-written lesson per category, with a link to
a short list of trusted sites.

Rejected: a snapshot taken during the review (the reader wants their code now; it can come later);
serving any file in the folder (the page doesn't need it, and it would make a file browser);
lessons written by Claude per finding (cost, variation, and they could be wrong).

## 016. A fix is given as code only when it's small and certain, and is never scored

Status: accepted (issue #36)

Each finding has two required fields: `fix_code`, the lines that replace the cited ones, and
`fix_lines`, how many they replace (0 to 20). Both are empty ("" and 0) unless the fix is small and
the agent is sure of the exact code; the parser refuses one without the other. The page shows the
old lines read from disk above the new ones, so the "before" is always true. Scoring ignores both
fields.

Rejected: always asking for code (a confident wrong fix teaches the wrong thing); a diff written by
the model (it can disagree with the file); optional fields (the model could skip deciding, and old
answers would pass unnoticed).

## 017. Review what the branch changes, found with read-only git that can't run the repository's programs

Status: accepted (issue #37)

Before a review, the tool asks git which files the checked-out branch changes since it left `main`
(or `master`, or a branch you choose), including uncommitted and new files. The agent gets that
list and is asked to review those files, reading others only for context. The page offers the
branch's changes by default, and the whole folder as the other choice; with no repository, base or
changes, it says so and reads the whole folder. Git runs with `core.fsmonitor` and hooks switched
off, no prompts and a 10-second limit, because the reviewed folder isn't trusted. The benchmark is
unchanged and still reviews whole folders.

Rejected: sending the diff (lines without context; the agent reads the files anyway); a git library
(a new dependency, and git itself is already on every machine that has a branch); comparing with
the tip of main (shows main's newer work as yours).

## 018. Reviews and answers are saved in one local SQLite file, with no scores

Status: accepted (issue #18)

Finished reviews, their findings and strengths, and your latest answer to each note go to
`~/.local/share/review-agent/reviews.db` (`demo.db` for the demo), through Python's own `sqlite3`.
The file is readable only by its owner, records its schema version, and can be switched off
(`--no-save`) or moved (`--db`). Nothing reads it to produce a score: "Got it" means read, not
fixed, so progress (#32) will come from problems that stop recurring, not from clicks.

Rejected: a JSON file (a crash mid-write can lose it; every question needs code); Postgres (a
server for one person); the browser's storage (trapped in one browser, out of reach of the
benchmark and of the owner's own queries).

## 019. Progress is a kind of problem that stops coming up in your branch reviews

Status: accepted (issue #32)

"What you're getting better at" uses only finished reviews of a branch's changes, leaves out notes
answered "Not a problem here", and says nothing until there are 5. It then compares the last 3 with
the ones before: a kind of problem seen at least twice before and not since is "getting better";
one in at least 2 of the last 3 is "still coming up", with its lesson. No scores, ranks or streaks.
It has its own page (`/progress`, linked from the top bar), not a place on the start page: it's for
now and then, and the start page asks one question. The demo can show it from a made-up history
written only to `demo.db`.

Rejected: counting "Got it" answers (they mean read, not fixed); including whole-folder reviews
(they re-find old code); per-problem titles instead of kinds (the agent words them differently each
time, so they can't be matched reliably yet); a percentage or chart (a number invites chasing it).

## 020. Saved reviews reopen whole; the checklist and the page share one set of groups

Status: accepted (issue #19)

The start page lists recent saved reviews; opening one restores its notes and answers, and the code
view reads the files as they are now. Any review exports as a Markdown checklist, built on the
server from `review_agent/checklist.py`, whose groups the page also uses. The checklist names the
folder, never its full path, and a review that didn't finish says so and lists nothing. The saved
file moved to schema version 2 (the cap), migrated in place.

Rejected: building the checklist in the browser (a second copy of the grouping); ticking boxes
for "Got it" (read is not fixed); a new file per version (people would lose their history).

## 021. The trust page shows each run's numbers from the report files, or "not measured yet"

Status: accepted (issue #21)

`/trust` reads `reports/bench-*.json`. For the newest report of each model it leads with plain
sentences that give the lowest and highest run ("I caught 12 or 13 of the 15 bugs"; "I missed 2
or 3"), each with a line on why it matters, and folds the exact run-by-run table underneath. Cost
per review is the report's total over its reviews, shown beside the total. A "How I'm tested" card
explains the method. Earlier reports give the trend. With no
reports it says "Not measured yet" and why. Unreadable reports are named. It always ends by saying
the reviewer can miss things and be wrong.

Rejected: averages (hide the run-to-run variation); counting unchecked findings as false alarms or
as catches (neither is known); a placeholder or estimated figure before the first run.

## 022. The product is called "second look"; its commands and repository keep their names

Status: accepted (issue #46, chosen by the owner)

The page, browser tab, README and explainer call it "second look": what it's for, not how it's
built. The commands, the Python package, the data folder and the repository stay
`review-agent` / `review_agent` / `claude-code-review-agent`, so links, setups and saved history
keep working.

Rejected: renaming everything (breaks links from the site and articles for a cosmetic gain);
"Take a second look" as the name (a sentence, not a name).

## 023. Contrast is a test, not a judgement; keys are single letters, only in the walk-through

Status: accepted (issue #22)

`tests/test_contrast.py` reads the colours from `app.css` and checks every pair the page uses for
text at 4.5:1 and every coloured mark at 3:1 (WCAG AA), in light and dark. A colour change that
fails can't be merged. The walk-through takes G, L, N and Esc, announced with
`aria-keyshortcuts`; the visible hints are hidden from screen readers and on touch screens. Keys
never fire while typing or with Ctrl, Alt or Cmd held.

Rejected: checking contrast by eye in screenshots (missed three failing pairs); shortcuts on
every page (only the walk-through repeats the same three choices); faded answered notes (opacity
pulled their text under 4.5:1; they get a sunk background instead).

## 024. The public demo is a recording replayed in the page, hosted as static files

Status: accepted (issue #50)

`make recording` asks the real server, in its public demo mode (`create_app(public=True)`: the
sample codebase only, no git, nothing saved), every question the page can ask, and writes
`static/recording.json`. On Vercel, `replay.js` answers the page from it. No server, no key, no
cold start. A test fails if the committed recording differs from a fresh one.

Rejected: a `--public` server on Render's free plan (built first; the first visit after 15 quiet
minutes waits about a minute); the same server on Vercel (its Python functions don't keep a
running review between requests); Render's paid plan (cost, for answers known in advance);
hosting real reviews (cost, abuse, strangers' code).

## 025. Demo videos: real runs, or a demo labelled as one

Status: accepted (issue #23, chosen by the owner; replaces "real runs only")

The video is recorded from the public demo, a scripted Claude, by `make video`. The "Demo: no
Claude, no cost" badge is in every frame and the caption says so. It will be re-recorded from a
real run once billing works.

Rejected: waiting for billing (no video on the site meanwhile); recording by hand (stale after
the first change to the page).

**Update to 022, 28 December 2026:** the owner renamed the GitHub repository to `second-look`.
GitHub redirects the old address, so links from the site and articles still work. The commands,
the Python package and the data folder keep their names, as before.
