# 09: The walk-through on your code, and the idea behind each problem

Date: 2026-12-27. Closes #17.

## In plain words

The walk-through now shows your actual code. Each problem opens on the lines around it, read from
your computer, with the problem line marked and the reviewer's explanation pinned underneath it.
"Show me more of the file" widens the view without asking Claude again, so it costs nothing. Each
problem also ends with "The idea behind it": a short lesson on the kind of mistake it is, such as
"Never trust what comes from outside", with a link to a trusted place to read more.

## Plan

Issue #17, rescoped after the redesign (decision 014): the walk-through said what was wrong in
words only, and a junior learns faster on the code itself.

- A server endpoint returns the lines around a cited line, read from disk when asked.
- It shows only files the review cited, inside the reviewed folder, under the agent's own guard
  rules.
- The why sits under the marked line. "Show me more" widens in steps, with no call to Claude.
- One hand-written lesson per finding category, each with a link checked by hand.
- The fix as code ("Try this instead") is #36, not here.

## What was done

- **`GET /api/reviews/{id}/code?file=&line=&around=`** (`review_agent/web/server.py`): the lines
  around `line`, with `start`, `end` and the file's length. Refuses in plain words:
  - a review that's still running or didn't finish (404);
  - a file the review didn't cite (404), so the page can't be used to browse the folder;
  - a file the guard wouldn't let the agent read: outside the folder, or a secrets file such as
    `.env` (403). It calls the same `check_tool_call` the agent's hook uses;
  - a file that moved (404), changed so the line is gone (409), or is over 1 MB (413).
  - `around` is capped at 200 lines either side.
- **Lessons** (`review_agent/lessons.py`): five, one per category, written by hand:
  - security, "Never trust what comes from outside" (OWASP Top 10);
  - correctness, "Check the edges" (boundary-value analysis);
  - reliability, "Plan for things going wrong" (errors and exceptions, Python tutorial);
  - performance, "Count the trips" (database access optimisation, Django docs);
  - maintainability, "Write for the next reader" (the refactoring catalogue).
  Each link was checked live (HTTP 200) on 27 December, and a test keeps them on a short list of
  trusted sites. The page gets them from `/api/config`.
- **The page:** the code under the impact line, titled "invoicing/store.py, line 50 · as it is on
  your disk now". The cited line is marked, with the why in a bubble beneath it. "Show me more of
  the file" goes 3, 12, 40, then 200 lines either side, and disappears once the whole file is
  shown. If the code can't be shown, the page says why and shows the why as text. The lesson card
  closes each note. The code scrolls sideways and can be focused with the keyboard.
- **10 new tests, 145 in all**, including one that reads the demo's three cited lines from the
  real invoicing codebase and checks they are the bugs the sample names: the SQL built from the
  search text, the coupon check the wrong way round, and the query inside the loop.

## How it was checked

- `make check`: 145 pass, lint and format clean.
- `make demo` in headless Chrome: the first and second notes, "Show me more" once, light, dark and
  phone. Screenshots in [`docs/design/`](../design/) (`serve-demo-walk*.png`).

## What I learned

- **Reuse the guard for anything that reads files.** The page's code view could have had its own
  path checks. Calling the agent's guard means one set of rules: if the agent may not read
  `.env`, neither may the page.
- **Allow less than the rules allow.** The guard would allow any file in the folder. The endpoint
  allows only the files the review cited, which is all the page needs, so it can't become a file
  browser.
- **Read the code now, and say so.** The lines come from disk when you open the note, not from a
  copy taken during the review. After you fix something the line may move; the caption says "as
  it is on your disk now", and a line that's gone is refused rather than shown wrong.
- **Write the lessons by hand.** Generated explanations would vary, cost money and could be wrong.
  Five short ones, checked once, cover every finding.
- **My tests can be wrong too.** Two failed first: one looked for the word "secret" in a refusal
  that says "may hold secrets"; one used a fake review where the demo's real one was meant.

## Questions you could be asked

**Couldn't another website read your code through this endpoint?**
No. The server answers only requests addressed to localhost, and browsers don't let one site read
another's responses unless the server allows it, which this one never does. On top of that it only
serves the lines of files the review itself cited.

**Why not show the code as it was when the review ran?**
Simpler, and what you want to see is your code now. If the line changed, the page says so instead
of showing a stale copy. A snapshot could come later if people find the shifting confusing.

**Why one lesson per category, not per problem?**
A category is the idea to learn ("never trust what comes from outside"); the problem is one
instance of it. Per-problem lessons would need Claude to write them, which costs money and can be
wrong.
