# 18: The revamp, done: what's built and what's waiting

Date: 2026-12-28. Closes the revamp; no new code.

## In plain words

The revamp started from a repository whose README claimed a working agent that wasn't there
(entry 00). It ends with second look: a read-only reviewer with a guard on every step, a
benchmark of 15 planted bugs it can't cheat on, and a page that walks a developer through each
problem on their own code, kindly, and says how far to trust it. Everything that can be built
and tested without spending money is done. What's left needs a paid API key (to run the reviewer
for real and measure it) or a video tool (to record the demo).

## What's built (entries 00 to 17)

- **The agent** (01, 07, 10): three read-only tools, a path guard on every call, a fixed answer
  shape, a spending cap. Findings say what could happen to a user, why, how to fix it (as code
  when it's small and certain), and what was done well.
- **The benchmark** (02 to 05): four codebases, 15 planted bugs each proven by a test, a frozen
  answer key the agent can't read, scoring rules fixed before any run, `make bench` with a dry
  run by default.
- **The page** (06, 08, 09, 11 to 17): who it's for decided before what it looks like; a ready
  check, then a walk-through on your own code with the idea behind each problem; your branch's
  changes first; answers saved on your computer; what you're getting better at; recent reviews
  and a Markdown checklist; "How far to trust me" in plain words; the name; keyboard, both
  themes and phones.
- **298 tests**, all against a fake Claude, so the whole thing is checked for free on every pull
  request.

## What's waiting, and on what

| Waits on | Issues | What it unlocks |
| --- | --- | --- |
| API billing | #9 | First live review; proof the guard refuses a real call |
| API billing | #10, #11 | The benchmark on Sonnet (three runs each), one comparison run on Opus |
| API billing | #12, #41 | Triage of findings that matched no planted bug, using saved answers |
| A measured result | #13, #14, #15 | The GitHub Action, the number on the site, the article |
| ffmpeg | #23 | Scripted demo recordings |
| Later, by choice | #20 | Posting a review as a pull request comment, after approval |

Until #10 runs, the trust page says "not measured yet", and so does the README. That's
deliberate: no number is shown that wasn't measured.

## What I learned across the revamp

- **Honest status first.** Saying "this is a scaffold" (00) made every later claim believable.
- **Decide who it's for before drawing it.** The early mockups looked like GitHub; the product
  only came together after the audience did (06).
- **Freeze the test before the run.** Planted bugs, a frozen key and fixed rules mean the score,
  when it comes, can't be nudged.
- **Free to test, expensive to run.** A scripted Claude let every feature be built, tried in
  `make demo` and tested without spending a cent.
- **Plain words are a feature.** The trust page was rewritten after "what's the interpretation
  of all this?". Numbers need a sentence that says what they mean.
- **One issue, one branch, one pull request.** Seventeen entries, each reviewable alone.

## Questions you could be asked

**So does it work?**
Everything around the model is built and tested. Whether it finds real bugs is the one thing not
yet measured; the benchmark is ready and waits on billing (#10). I'd rather say that than guess.

**What would you do first with billing?**
#9: one live review, and prove the guard refuses a real out-of-folder read. Then #10, three runs
of each codebase, so the result is a range, not one lucky number.

**Why stop here instead of building the GitHub Action?**
An action that posts reviews before the reviewer is measured would be asking people to trust an
unmeasured tool. The order is: measure, then publish, then automate.
