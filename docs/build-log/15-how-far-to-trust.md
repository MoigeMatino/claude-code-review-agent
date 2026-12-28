# 15: How much should you trust me?

Date: 2026-12-28. Closes #21.

## In plain words

A new page, "How far to trust me", says how well the reviewer did on its own test: code with bugs
planted on purpose, where the right answers are known. It shows how many it caught, how many it
named right, how often it raised a false alarm, and what a review cost, exactly as the test's
report files record them. Today there are no reports, because running the test costs money, so
the page says "Not measured yet" and explains why, rather than showing a number it doesn't have.
It always ends the same way: I can miss things and be wrong; treat me as a careful colleague, not
the final word.

## Plan

- Read the benchmark's report files (`reports/bench-*.json`) as they are.
- For the newest report of each model: caught, named right, false alarms on the clean codebase,
  findings no person has checked yet, cost. Earlier reports show the trend.
- No reports: "Not measured yet", with what the test set holds.
- A report that can't be read is named, never skipped quietly.

## What was done

- **`review_agent/trust.py`:** reads every report, newest first, grouped by model. Each run's
  numbers are kept as a list (12, 12 and 13), not averaged into one. The only figure it works out
  is cost per review: the report's total divided by its number of reviews, with the total shown
  beside it. It reads only how many bugs were planted and where, never which lines.
- **`GET /api/trust`** and the page at `/trust`, linked from the top bar next to "Your progress".
  `--reports DIR` points the server at another folder of reports.
- **Unfinished reviews and unchecked findings are shown.** "Not yet checked by a person" counts
  the findings that matched no planted bug: each is either a real extra problem or a false alarm,
  and the page says exactly that, without calling them either.
- **Two made-up sample reports** in `tests/fixtures/reports`, for the tests and for seeing the
  filled-in page. Their model is named "sample (made up)", so the page says so wherever it shows
  them.
- **8 new tests, 245 in all.** They cover:
  - "not measured yet";
  - numbers equal to the file's;
  - newest first, with the trend;
  - unreadable reports named;
  - a report written by the real benchmark code, not a hand-made one;
  - the page learning only counts from the answer key;
  - the endpoint and the route.

## How it was checked

- `make check`: 245 pass, lint and format clean.
- In headless Chrome: the real state ("Not measured yet") and the sample reports, light, dark and
  phone (`docs/design/serve-demo-trust-*.png`).

## What I learned

- **"Not measured yet" is a result.** The temptation on a trust page is to show something. Saying
  what's ready, why it hasn't run and that no number will be invented is more trustworthy than
  any placeholder.
- **Keep each run's number.** Averaging three runs into 12.3 hides that the reviewer varies.
  "12, 12 and 13" shows it.
- **Test against what the real producer writes.** The hand-made sample reports could drift from
  the benchmark's format. One test builds a report with the benchmark's own code and reads it.
- **Name what you can't read.** A broken report file silently skipped would change the numbers
  without anyone knowing.

## Questions you could be asked

**Why show "not yet checked by a person" at all?**
Because those findings are unknown: some may be real problems the planted bugs didn't cover, some
false alarms. Counting them as either would make the reviewer look better or worse than the
evidence says.

**Why does the page read the answer key?**
Only to say how many bugs were planted and in which codebases. It never sends the lines or titles
anywhere, and the agent itself still can't read the key.

**Where would the numbers come from?**
`make bench`, once billing is set up (#10). Its report files are what this page reads; nothing
else feeds it.
