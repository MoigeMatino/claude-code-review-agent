# 13: What you're getting better at

Date: 2026-12-28. Closes #32.

## In plain words

A new page, "Your progress", tells you what you're getting better at: "Security: came up 3 times in your
earlier reviews, and not in your last 3." It also says what's still coming up, with the lesson
that might help. It's built only from reviews of your own changes, saved on your computer, and it
stays quiet until there are enough of them to compare. There are no scores, ranks or streaks:
progress is a kind of problem that stops turning up in your code, not a number that goes up when
you click.

## Plan

- Count only finished reviews of a branch's changes: they show code you just wrote. Whole-folder
  reviews keep finding the same old code.
- Leave out notes answered "Not a problem here": they were false alarms.
- Say nothing until there are 5 such reviews. Then compare the last 3 with the ones before, by
  kind of problem.
- "Getting better at": came up at least twice before, not at all in the last 3. "Still coming
  up": in at least 2 of the last 3, with the idea behind it.
- Let the demo show it, with a made-up history written only to the demo's file.

## What was done

- **`review_agent/progress.py`:** the comparison, as a plain function of the history (the kinds of
  problem in each review, oldest first), so it's easy to test and to change. The thresholds are
  named constants at the top.
- **`Store.branch_history()`:** reads that history from the saved reviews: finished, of a
  branch's changes, in time order, without false alarms. A review that found nothing counts too:
  it's evidence that a problem has gone.
- **`GET /api/progress`:** the result, or "not enough yet" with how many reviews are needed.
- **Its own page, `/progress`,** reached from a quiet "Your progress" link in the top bar. Kinds of
  problem get plain names ("Edge cases and logic", not "correctness"), and each links to its
  lesson. Before there are enough reviews, it says when it will have something to say. In the
  demo, the note says the reviews are a made-up sample.
- **`make demo-history`** (`review_agent/sample_history.py`): seven sample reviews of a pretend
  shop's branches over five weeks. Security comes up in three of the first four and not since,
  edge cases keep coming up, and one false alarm is answered "Not a problem here". It writes only
  to a file named `demo.db`, replaces its own earlier sample, and leaves other rows alone. Every
  sample review has the folder `/sample/shop`.
- **`docs/data.md`:** the same comparison as a query you can run yourself.
- **14 new tests, 219 in all.** They cover: quiet below 5; once isn't enough to have gone away; one
  recent return means it hasn't gone; what keeps coming up; no score words anywhere in the result;
  the history skipping whole-folder, unfinished and false-alarm reviews; the sample's story; the
  sample replacing itself and never going into a real file; and the endpoint.

## A change after the first version

The first version put the card on the start page, under the form. The owner moved it to its own
page: you come to the start page to get a review, and progress is something you look at now and
then, not every time you're about to open a pull request. The start page is back to one question.

## How it was checked

- `make check`: 219 pass, lint and format clean.
- `make demo` on a scratch `demo.db` with the sample history, in headless Chrome: light, dark and
  phone, and an empty file for the "nothing yet" page (`docs/design/serve-demo-progress*.png`).
  Screenshots caught three things, all fixed: sentences running off the card on a phone (a
  `nowrap` meant for short labels), the intro line crowding the heading, and a script error on
  the empty page (it went on to read lists that weren't there).

## What I learned

- **Decide what counts before deciding what to show.** The first question wasn't the card's
  design but which reviews are evidence. Whole-folder reviews would have told you that old code
  is still old.
- **A review that finds nothing is data.** Leaving out empty reviews would make every problem look
  like it's still around.
- **Quiet is a feature.** With too few reviews, any "trend" is the reviewer's own variation. The
  card says nothing rather than guess.
- **Where something lives says how often it's for.** The start page is for every review; progress
  is for now and then. Putting it on the start page made it compete with the one question there.
- **Label made-up data where it's shown, not only where it's made.** The sample history was
  clearly named in the code, but the page said "your reviews". It now says it's a sample.

## Questions you could be asked

**Why not a score or a progress bar?**
A score rewards clicking "Got it", not fixing. The tool is for learning, so progress has to come
from the code itself: a kind of problem that stops showing up.

**Why compare the last 3 with the rest, and why 5 at least?**
Three recent reviews are enough to notice an absence, and the two or more before give something
to compare against. Fewer than that and the reviewer's own variation would look like a trend. The
numbers are constants at the top of `progress.py`, to be tuned once real histories exist.

**Couldn't a problem stop coming up just because the recent changes were different?**
Yes, and that's the honest limit: if your last three branches touched no database code, SQL
injection can't come up. The card says "not in your last 3", which is exactly what's known, not
"you've mastered it".

**Why a page of its own?**
Because you'd look at it now and then, not every time you get a review. On the start page it
competed with the one question that page asks.

**Why is the demo's history made up?**
The demo always gives the same review, so it could never show progress. The sample lets you see
and query the feature without spending anything, and it's kept in the demo's own file, marked as a
sample.
