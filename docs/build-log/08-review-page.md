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
- **The page** (`review_agent/web/static/`), a ready check and a walk-through (see "The
  redesign" below):
  - G1's type and colours, IBM Plex Sans and Mono (included, with their licence), with softer
    corners; light and dark;
  - the question, the folder, the cap, three promises, and this session's earlier reviews;
  - live steps with the current one marked ("I'm reading your code…");
  - **the ready check:** the answer first ("Almost ready. Two things first."), the reviewer's
    summary, problems grouped "Before your pull request", "Worth fixing", "When you have time",
    and "What you did well";
  - **the walk-through:** one problem at a time, introduced by the reviewer, with what could
    happen, why, how to fix it, where, and how sure it is. "Got it, next", "Later" and "Not a
    problem here" stay on the page for now: saving answers is #18;
  - **the end:** what you'll fix, what's left, and "run me again to check them";
  - signed with the model, time, and cost against the cap.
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

## The redesign

The page went through three more rounds after Agatha tried it. All of them are in the inventions
folder (`design-options/2026-12-27-generic/` and `2026-12-27-essence/`).

**1. "It looks generic."** The type and colours were the ones she chose (G1); the layout was the
problem: one centred column of boxes. Three layouts with the same type and colours: J1, notes
beside the code; J2, a checklist rail with one note at a time; J3, a printed report. I recommended
J1. Agatha chose J2: "cleaner, even for a learner. More bearable, visually and cognitively." J3
was "a bit much". J2 was built.

**2. "Too report card like, a bit uptight."** Red capitals ("FIX BEFORE THE PR · 1 OF 2 · I'M
SURE"), a red alert box, a form-like grid and a "0 of 2 done" bar read as grading. Softening them
helped a little, and never got committed.

**3. "We're not catching the essence."** Asked to think as a product and UX strategist, I went back
to `docs/product.md` instead of the last screen. Every version so far was a different way of laying
out a list of findings: the tool's question ("what did I find?"), not the person's ("am I ready?",
"help me get ready"). Three concepts: L3, a ready check; L1, a walk-through of each problem over the
code; L2, a conversation with the reviewer.

Agatha loved L2's conversation. Asked whether chattiness has a downside, I listed six: it looks
like every AI chat, each question costs money, models cave when pushed back on, chat gets wordy, it
hides the overview, and it can do the thinking for a learner. To keep it cheap she chose **the L3 to
L1 flow, written in L2's voice, with no chat box**. Decision 014.

The build was checked in headless Chrome: every view, light and dark, phone, and the answers. That
found four things, fixed: the end showed a green tick while something was still waiting; the
overview's button still said "Walk me through it" after you'd started; and on a phone the step bar
crowded the header and the buttons wrapped badly.

## What I learned

- **A localhost server is not private by default.** Any website you visit can send requests to
  127.0.0.1. Three small checks close that: the Host header, the Origin header, and JSON only.
- **FastAPI validates the body before the endpoint runs.** My first origin check ran inside the
  endpoint, so a form post was refused with a confusing validation error (422). Moved into a
  dependency, it runs first and answers plainly (415, 403).
- **A demo can still be honest.** Swapping only the model call, and keeping the guard, parser and
  status handling real, makes the demo a true test of everything except the model. It also gives a
  free way to record demos (#23).

- **Restyling can't fix an experience.** Five rounds of type and colour, then three layouts, all
  showed a list of findings. What fixed it was asking what the person wants to know first.
- **Answer the user's question, not the tool's.** "Almost ready. Two things first." comes before
  any finding.
- **Warmth can come from words instead of a chat.** The reviewer's voice gives most of a
  conversation's feel without a paid call per question.
- **Design for the learner's load, not the designer's taste.** My picks were the most distinctive;
  the owner's were the calmest, which fit the person this is for.

## Questions you could be asked

**Why not make it a chat?**
A chat looks like every other AI product, every question is another paid call, and models tend to
agree when a user pushes back, which would teach the wrong thing. The walk-through keeps the
reviewer's voice, and "Not a problem here" is recorded as an answer, so it can count as a false
alarm instead of changing the reviewer's mind.

**Why open with "Almost ready" instead of the findings?**
Because that's the question the person has. The findings are the reasons behind the answer.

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
