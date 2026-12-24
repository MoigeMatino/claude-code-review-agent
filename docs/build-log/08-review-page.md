# 08: The review page, and a demo you can try

Date: 2026-12-24. Closes #16.

## In plain words

The code reviewer now has a page. You open it in your browser, paste the folder you're about to
send for review, and watch what the reviewer is doing, step by step, until the result appears:
what's good, then what to fix, grouped by how soon. It only runs on your own computer. Because
real reviews need a paid account, there's also a demo mode that anyone can try for free: it plays
a recorded review through the real machinery, and says clearly that it's a demo.

## Plan

Issue #16, as reworded after [`docs/product.md`](../product.md): one question, a box for the
folder, the spending cap, and what it's doing while it works. Agatha wanted to try the page
herself before billing is set up, so a demo mode joined the plan.

- FastAPI and uvicorn (approved before the UI plan started).
- One HTML page, plain JavaScript and CSS, no build step.
- Progress streamed live.
- On this computer only, and protected from other websites.
- Demo mode: the real code, with a scripted Claude.
- The full letter and notes stay in #17; this page shows a basic result.

## What was done

- **`review-agent-serve`** (`make serve`, `make demo`), in `review_agent/web/server.py`:
  - `GET /` serves the page;
  - `POST /api/reviews` starts a review in the background;
  - `GET /api/reviews/{id}/events` streams each step, then the result, as server-sent events. A
    stream can be read again after it ends, so a reloaded page can catch up;
  - `GET /api/reviews` lists this session's reviews.
- **Checks before a review starts:** the folder must exist, and the cap must be between $0.05 and
  $5.00. Both refusals are in plain words.
- **Safety** (decision 013):
  - it listens on 127.0.0.1 only;
  - it answers only requests addressed to localhost, which blocks DNS rebinding;
  - it starts a review only from JSON with no foreign Origin. A web page can send a form to your
    computer without asking, but not JSON, so another site can't start a paid review.
- **Demo mode** (`review_agent/demo.py`): a scripted stand-in for the SDK's `query`. It plays six
  steps (list files, read three, search, read the tests), calling the **real guard** on each, then
  returns a sample review of the invoicing codebase. That answer goes through the **real parser**.
  The sample's lines (50, 22, 89) and both strengths were checked against the code.
- **The page** (`review_agent/web/static/`):
  - the G1 design: IBM Plex Sans and Mono (included, with their licence), the chosen colours,
    light and dark;
  - the question, a folder box, the cap and three promises;
  - live steps with the current one marked;
  - a basic result: the summary, "What's good", and findings grouped "Fix before you open the PR",
    "Worth fixing", "When you have time", each with its file, line and what could happen;
  - signed with the model, steps, time and cost;
  - this session's reviews.
  - A stopped review says why ("It reached your $0.50 cap before finishing…") and shows nothing
    else: an unfinished review isn't a result.
- **19 new tests, 135 in all:**
  - the stream: steps, then the result, readable again;
  - stopped and crashed reviews;
  - history order;
  - refusals: missing folder, cap out of range, another site, a form post, a non-local host;
  - the server binds to 127.0.0.1;
  - the demo runs the real review, and the real guard sees every scripted call.

## How it was checked

- `make check`: 135 pass, lint and format clean.
- I ran `make demo` and clicked through it in headless Chrome, light and dark, desktop and phone
  (screenshots in [`docs/design/`](../design/)).
- That walk-through found three problems, fixed before committing:
  - on a phone the folder box grew to a huge height;
  - moving focus to the result drew a heavy ring round it;
  - the strengths had no visible label.
- Not tried: `make serve` against the real Claude. That needs billing (#9), and real reviews cost
  money.

## What I learned

- **A localhost server is not private by default.** Any website you visit can send requests to
  127.0.0.1. Three small checks close that: the Host header, the Origin header, and JSON only.
- **FastAPI validates the body before the endpoint runs.** My first origin check ran inside the
  endpoint, so a form post was refused with a confusing validation error (422). Moved into a
  dependency, it runs first and answers plainly (415, 403).
- **A demo can still be honest.** Swapping only the model call, and keeping the guard, parser and
  status handling real, makes the demo a true test of everything except the model. It also gives a
  free way to record demos (#23).

## Questions you could be asked

**Why not React?**
One page with a form, a list of steps and a result. Plain JavaScript does it with no build step
and nothing to keep updated. A framework would be for a bigger app.

**Why server-sent events instead of WebSockets?**
Progress only flows one way, from the server to the page. Server-sent events do that over plain
HTTP, and browsers reconnect them automatically.

**How do you stop a website from using your local server?**
It listens on 127.0.0.1, rejects requests not addressed to localhost, and starts reviews only
from JSON with no foreign Origin. Browsers won't send cross-site JSON without permission, which
this server never grants.

**Isn't the demo fake?**
Only the model is. The scripted steps go through the real guard, and the answer goes through the
real checks. The page says it's a demo and that every demo review returns the same sample.

**What happens if a review hits the cap?**
The page says it stopped at the cap and shows nothing else. Showing what it found so far would
look like a complete review with fewer problems.
