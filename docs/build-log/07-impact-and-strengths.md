# 07: What could happen, and what was done well

Date: 2026-12-24. Closes #31.

## In plain words

The reviewer now writes for someone without a senior engineer to ask. Each problem it finds says
what could happen to a person using the app if the code ships, not only what's wrong with the
code. Each review also names up to three things the code does well. Those strengths are shown but
never counted in the score, so the test of how good the reviewer is stays exactly as it was.

## Plan

From [`docs/product.md`](../product.md) (#30): the letter opens with what's good, and every note
says what could happen to a user. The agent has to produce both, so the schema changes. Do it
before the first live run (#9), so the benchmark measures the prompt people will actually use.

## What was done

- **The schema** (`review_agent/findings.py`):
  - each finding has a required `impact`;
  - each review has a required `strengths` list of at most three non-empty strings.
- **The parser** now returns a `Review` (summary, strengths, findings) instead of a pair. It refuses
  an answer in the old shape with a clear message, for example "the answer needs a strengths list
  of non-empty strings".
- **The prompt** says who the reader is (a developer with no senior engineer nearby). It asks for
  impact, cause and fix in plain words, and for up to three real strengths tied to the code, or
  none: "Praise is not a finding."
- **The output:**
  - the command line shows "What's good" under the summary, and "What could happen" and "Why"
    on each finding, with a blank line between findings;
  - `--json` includes both new fields;
  - the benchmark's JSON records strengths per review, marked as never scored.
- **The scorer is untouched.** `docs/scoring.md` now says strengths aren't findings.
- 9 new tests, 116 in all:
  - impact and strengths are kept;
  - every way of getting them wrong is refused;
  - an answer in the old shape is reported as invalid output, not as a clean review;
  - praise naming a planted bug's exact file and line catches nothing.
- Decision 012; README example, explainer and scoring doc updated.

## How it was checked

`make check`: 116 pass, lint and format clean. The frozen-benchmark test still passes: the answer
key and the codebases are unchanged.

## Not proven yet

- **Whether the model writes useful strengths, or flattery.** Only live reviews will show it (#9).
  If it pads, the prompt changes before the benchmark runs, not after.
- **Whether `maxItems` is honoured.** The schema caps strengths at three with `maxItems`. If the
  SDK's structured output doesn't enforce it, the parser still refuses a fourth, and the review
  comes back as invalid output. The first live run will show which.

## What I learned

- A product decision reached all the way down to the agent's output format. Deciding who the tool
  is for (06) changed what the model must say, not only how the page looks.
- Keeping strengths out of the score is a deliberate line: the benchmark measures problems found
  and false alarms, and nothing can check praise against an answer key.
- A test with "praise that names the exact buggy line" is a cheap way to prove the scorer can't be
  fooled by it, even by accident.

## Questions you could be asked

**Why make the model say what could happen to a user?**
A junior can fix "f-string in SQL" without understanding why it matters. "Anyone could list every
customer's email" makes the risk real, and helps them judge what to fix first.

**Doesn't praise make the reviewer less rigorous?**
It's capped at three, has to be specific and tied to the code, and is kept apart from findings.
The prompt says to return none if nothing stands out. Whether it flatters is checked in live runs.

**Why not score the strengths?**
There's nothing to check them against: the answer key lists bugs, not good code. Scoring them
would add a number that measures nothing.

**Why require the fields instead of making them optional?**
A missing field usually means an old or broken answer. Requiring them makes that visible: the
review is refused with a reason, rather than shown with gaps.
