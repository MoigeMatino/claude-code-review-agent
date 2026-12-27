# 10: Try this instead: the fix as code

Date: 2026-12-27. Closes #36.

## In plain words

When the reviewer is sure of a small fix, it now writes it as code, not only in words. The page
shows the line as it is now and the line as it should be, one under the other, like a reviewer
pointing at your screen and saying "change this to this". When the fix isn't small or certain, it
stays in words: a guessed piece of code would teach the wrong thing. The benchmark never scores
the fix, so the test of how good the reviewer is stays exactly as it was.

## Plan

Issue #36, from the redesign (decision 014): "Try this instead" was in the L1 concept, but the
agent's answer only had a sentence for the fix.

- Two new fields on each finding: the code, and how many lines it replaces. Both empty unless the
  fix is small and certain.
- The parser refuses a fix that doesn't add up.
- The prompt says when to give one, and never for lines it hasn't read.
- The page shows the old lines from disk and the new ones below; the command line prints them too.
- Not scored.

## What was done

- **The schema** (`review_agent/findings.py`): each finding has two new required fields:
  - `fix_code`: the lines that replace the cited ones, indented as they'd be in the file, or "";
  - `fix_lines`: how many lines it replaces, starting at the cited line, from 0 to 20.
- **The parser** refuses, in plain words: code without lines, lines without code, whitespace
  posing as code, more than 20 lines, and an answer missing either field (the old shape).
- **The prompt**: give the fix as code only when it's small and you're sure of the exact code;
  never write code for lines you haven't read.
- **The page:** under "How to fix it", a "Try this instead" box: the old lines from disk marked
  "−" with their numbers, the new ones marked "+". The marked lines in the code view above cover
  everything the fix replaces. Screen readers hear "Remove:" and "Add:". With no code fix, the
  box doesn't appear.
- **The code endpoint** takes `span`, the number of lines a fix replaces (1 to 20), so the old
  lines always come back whole; a span past the end of the file is refused.
- **The command line** prints `Try this instead (line 50):` and the code under each finding.
- **The demo sample:** fixes as code for the SQL injection (one line becomes three) and the coupon
  check (one line); the N+1 fix stays in words, because the right JOIN depends on more than those
  lines.
- **19 new tests, 164 in all.** One reads the lines each demo fix replaces from the real invoicing
  code and checks the fix changes them and keeps their indentation. Another checks that a finding
  with a fix scores exactly like one without.

## How it was checked

- `make check`: 164 pass, lint and format clean.
- `make demo` in headless Chrome: all three notes, light, dark and phone
  (`docs/design/serve-demo-walk*.png`).

## What I learned

- **Two fields that only make sense together need a rule that says so.** Code with nothing to
  replace, or lines to replace with no code, would draw a broken diff. The parser refuses both.
- **Make "no answer" a real answer.** Required fields with an explicit empty value ("" and 0) make
  the model decide every time, and the old shape is refused instead of silently accepted.
- **Say when not to.** The prompt's most important line is the limit: small, certain, and only for
  lines it has read. A wrong fix shown as code looks more trustworthy than a wrong sentence.
- **Compare what matters in a test.** My first scoring test compared whole score objects, which
  include the findings, so they could never be equal. It now compares what was caught and missed.

## Questions you could be asked

**Why not always give the fix as code?**
Because a confident-looking wrong fix is worse than a sentence. Juniors copy code. The agent gives
code only when it's small and certain, and the benchmark (#10) will show whether it keeps to that.

**Why replace whole lines instead of showing a diff the model writes?**
A model-written diff can disagree with the file. Here the old lines come from disk and only the new
ones come from the model, so the "before" is always true.

**Does this change the benchmark?**
No. The fix is never scored, like the suggestion and the strengths. A test proves a finding scores
the same with or without it. The prompt did change, before the first live run, so every run will
use it.
