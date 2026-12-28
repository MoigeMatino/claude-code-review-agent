# Who this is for, and what it's for

Decided on 24 December 2026, before any of the review UI was built (#30). The agent and the
benchmark come first; this page decides what the UI on top of them is for. Features, voice and
design follow from it.

## The person

A developer working without a senior engineer nearby: a solo developer, a junior on a small team,
someone fresh from a bootcamp. They can write working code. What they're missing is the person who
reads it before anyone else does and says "this will hurt you, here's why".

## The moment

Just before they open a pull request. "Check my work before anyone sees it."

Not after the pull request is open: that's a different moment, with a different audience (a team
lead deciding what to review first). Posting a review to a pull request (#20) waits until later.

## The job

1. Catch the problems that matter: the ones that would hurt someone using the app.
2. Explain each one in plain words: what could happen, why, how to fix it.
3. Help them learn, so the next pull request is better.

It is not a grade, a gate or a linter. It skips style and anything a linter would catch.

**Success for the user:** they fix real problems before review, understand why, and trust the tool
exactly as much as it has earned.

## The voice

A kind, specific senior colleague:

- **starts with what's good**, and means it: specific strengths tied to the code (#31);
- **says what to fix first**;
- **explains why** in words a junior understands, with a "learn more" for the idea behind it;
- **admits uncertainty**: "I'm sure about this", "Fairly sure: worth checking";
- **never shames**: no scores on the person or their code.

## What that changes in the product

| Instead of | It does |
| --- | --- |
| Severity words (critical, high, medium, low) | Groups by what to do: "Fix before you open the PR" (critical, high), "Worth fixing" (medium), "When you have time" (low). Severity stays underneath, for the benchmark |
| A list of findings | A short letter first: what's good, what to fix first, what the review cost. Then the notes |
| Explanation and suggestion | What could happen to a user, why, how to fix it (#31). The code is shown on request, around the line |
| Real issue / false alarm / won't fix | "Fixed it" / "Not a problem here" / "I'll leave it". Same meanings: "Not a problem here" is a false alarm in the benchmark's count |
| A benchmark tab | "How much should you trust me?": caught X of 15 planted bugs, Y false alarms, cost per review, in plain words. Says "not measured yet" until it is |
| Points, badges, streaks | No game. "What you're getting better at" (#32): problems that used to come up and haven't since |

Why not gamify it: points for clicking "Fixed it" reward the click, not the fix, and those answers
feed the false-alarm count. A score on a junior's code teaches less than it stings. Progress is
shown only when the code itself has changed.

## The first version

In: start a review of a local folder; see what it's doing while it works; the letter and the notes;
answers on each note; cost on every review and a cap; history; export as a Markdown checklist; the
trust page.

Later: posting to pull requests (#20), reviewing a GitHub link, progress over time (#32).

## The design (chosen 24 December)

Five rounds of mockups, each changed by what the one before showed. The full story and every
screenshot are in the build log ([06](build-log/06-who-its-for.md)).

**Chosen:** one typeface family, IBM Plex Sans with IBM Plex Mono for code. Off-white and ink with
one deep teal; red, amber and green only for what to fix. Small corners, no shadows, square
buttons. **A serious look and a kind voice:** the friendliness is in the words, not the styling.

![The chosen design, light](design/G1-plex-light.png)

Its own look on purpose: not the personal site's fonts or colours, and not the typefaces that have
become the default look of AI products.

### The experience (chosen 27 December)

The first builds laid out a list of findings in different ways: cards, then a checklist rail. In
use they looked generic, then like a report card. Restyling didn't help, because the experience
underneath stayed the same. Going back to the person and the moment (build log
[08](build-log/08-review-page.md)):

- They're about to show their work, alone with it. Their questions are **"Am I ready?"** and
  **"Help me get ready."** The page answers those, not "what did the tool find?".
- A senior's review is a **walk-through**: point at the line, say why, show the better version,
  name the idea.
- It ends with a **moment**: what's done, what's left, and "run me again to check".

**Chosen: a ready check, then a walk-through, in the reviewer's voice.**

- **The ready check** opens with the answer ("Almost ready. Two things first."), the reviewer's
  summary, and "Walk me through it". The problems sit below as cards grouped by what to do, with
  "What you did well" beside them.
- **The walk-through** shows one problem at a time. The reviewer introduces each one ("Let's start
  with the one that matters most."); then what could happen, why it happens, how to fix it, and
  where. The answers are "Got it, next", "Later" and "Not a problem here". A step bar ends at
  "Ready".
- **The end** says what you'll fix, what's left for later, and to run it again.
- **No chat box.** A conversation (concept L2) felt the most like a mentor, but every question
  would be another paid call, and it looks like every other AI chat. The voice carries the warmth
  instead, at no extra cost.

![The ready check, light](design/serve-demo-light.png)

![The walk-through](design/serve-demo-walk.png)

The code around the line and "The idea behind it" came next (#17, build log 09), then "Try this
instead" as code (#36, build log 10) and reviewing a branch's changes rather than a folder (#37,
build log 11), then saving your answers (#18, build log 12) and "What you're getting better at" (#32, build log 13). Then reopening saved reviews and "Copy as a
checklist" (#19, build log 14), and "How much should you trust me?" (#21, build log 15). Last, the keyboard, both themes
and phones (#22, build log 17): single keys in the walk-through, contrast checked by a test.

## The name

"second look" (chosen 28 December, #46): a careful second pair of eyes before you open a pull
request. It sets the right expectation: helpful, and not the final word. The repository is
`second-look` too; the commands keep the first name, `review-agent`.
