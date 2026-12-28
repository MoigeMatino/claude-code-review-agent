# 12: Your answers, saved

Date: 2026-12-28. Closes #18 (the benchmark part moved to #41).

## In plain words

Until now, answering a note ("Got it", "Later", "Not a problem here") was forgotten when you
closed the page. Now each finished review and your answers are saved in one small file on your
computer, a SQLite database. You can open it yourself and ask it questions: which kinds of problem
keep coming back, and where the reviewer is often wrong. This is the ground for "What you're
getting better at" (#32), which needs a history to compare against.

## Plan

- Save each finished review: when, which folder and branch, how many files changed, the model, the
  cost, every finding and the strengths. Save each answer against its finding.
- One SQLite file, from Python's standard library: no new dependency, no server.
- Real reviews and demo reviews in separate files, so practice never mixes with your history.
- Make it easy to look inside: a `make` command and a guide of questions to ask.
- Move "the benchmark report uses the answers" to its own issue (#41): no benchmark run exists yet
  to test it against.

## What was done

- **`review_agent/store.py`:** four tables (reviews, findings, strengths, answers) in
  `~/.local/share/review-agent/reviews.db`, or `demo.db` for the demo. The schema has a version
  number, and a file from a newer version is refused in plain words rather than misread. The
  file is readable by you only. Each save is all or nothing.
- **Answers keep the latest.** Answering a note again replaces the earlier answer, with the time.
  The database itself refuses any answer other than the three.
- **The server** saves a review when it finishes (in a worker thread, so the page never waits) and
  takes answers at `PUT /api/reviews/{id}/answers/{position}`, same-origin only. If saving fails,
  the review still shows; only the saving is lost, and the server says so. `--db` saves elsewhere;
  `--no-save` saves nothing. On start it prints where it saves.
- **The page** sends each answer as you give it. It never waits for the save and never blocks you.
  The walk-through shows the most urgent notes first, so each note carries its place in the
  review, and answers are saved by that place, not by the order on screen.
- **`make db` and `make demo-db`** open a SQL prompt on the file. It's Python's own, so there's
  nothing to install.
- **`docs/data.md`:** the tables, questions to ask them, and what the numbers can't tell you.
- **15 new tests, 205 in all.** They cover saving, replacing answers, answers that survive a
  restart, refusals, permissions, the schema version, and that a failed save leaves nothing
  half-written. On the server side: saving, answering, refusals, another site trying to answer
  for you, and saving nothing.

## How it was checked

- `make check`: 205 pass, lint and format clean.
- `make demo` in headless Chrome: a review answered "Not a problem here", "Later", "Got it". All
  three were read back from the file on the right findings. File mode `-rw-------`.
- Every query in `docs/data.md` was run against that file; `make demo-db` was tried against a
  copy.

## What I learned

- **The order on screen isn't the order in the data.** The walk-through sorts notes by urgency.
  Saving answers by their place on screen would have attached them to the wrong findings, quietly.
  Each note now carries its own position.
- **Tests must never touch the real home folder.** The first run of the server test made an
  empty `demo.db` in `~/.local/share`. Every test now gets a temporary data folder, set
  once for all tests.
- **A test client can hide background work.** Without `with`, Starlette's test client starts a new
  event loop per request, so a save started in one request never finished. The real server runs
  one loop. The tests now do too.
- **Answers measure the reviewer before they measure you.** "Not a problem here" is a direct
  signal of a false alarm. Learning is slower to see: it shows as a kind of problem that stops
  coming back, across several reviews.

## Questions you could be asked

**Why SQLite and not a JSON file or Postgres?**
It's in Python's standard library, it's one file with no server, saves are all or nothing even if
the page crashes, and questions like "false alarms by category" are one query. Postgres would mean
running a server for one person; a JSON file can be corrupted by a crash mid-write.

**Can this show that someone is learning?**
Partly, and only over time. The honest signal is a kind of problem that stops turning up in new
reviews, compared like with like (branch reviews, per changed file). Clicks prove nothing: "Got it"
means read, not fixed. That's why there are no scores: they'd reward clicking.

**Is it private?**
It stays on the computer, readable only by its owner, and `--no-save` turns it off. It holds
folder names, findings and suggested code, which is why it isn't sent anywhere.

**What happens when the tables need to change?**
The file records its schema version. A later version will add a migration step; a file from a
newer version is refused rather than misread.
