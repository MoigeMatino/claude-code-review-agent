# 06: Who it's for, before what it looks like

Date: 2026-12-24. Closes #30.

## In plain words

Before building the screens for the code reviewer, I drew three designs. Looking at them, I
realised I'd never decided who the tool was for, so every design fell back on how GitHub looks. We
stopped and decided: it's for developers who don't have a senior engineer to check their work, used
just before they ask their team to review it. That one decision changed what the tool says, what it
shows first, and how it looks: a serious tool with a kind voice, which explains problems and helps
you learn instead of grading you.

## Plan

The approved UI plan started with mockups: two or three designs, pick one, then build issues #16 to
#22. The plan named features (cards, filters, triage, a benchmark tab) but no audience.

## What happened

Five rounds of mockups. All screenshots are kept outside the repo, in the design folder; the chosen
one is in [`docs/design/`](../design/).

1. **Three layouts on the same sample review:** a proof sheet with notes in the margin, a terminal,
   and a quiet app with a sidebar. Agatha's verdict: all of them looked like GitLab or GitHub review
   screens, "very mathematical". She liked the proof sheet best, but asked the real question: had
   we defined what this is for, and for whom?
2. **Audience first.** Three candidates, each implying a different product:
   - a hiring manager looking at a portfolio, who wants the evidence;
   - a developer without a senior engineer, who wants to know if their code is OK, and why not;
   - a team lead with too many pull requests, who wants a triage queue.

   Chosen: the developer without a senior, just before opening a pull request. Redrawn as a letter
   from a colleague, notes grouped by what to do, plain words, human answers and a "How much should
   you trust me?" page. Agatha: "much better".
3. **Its own fonts.** The page still used the personal site's fonts, which made it look like her
   site "and therefore AI like". Three friendlier pairings (Atkinson Hyperlegible, Lexend, Nunito).
   Verdict: all "a bit teen".
4. **Grown up.** The young look wasn't only the fonts: pastel bubbles, pill buttons, big rounded
   corners, a gradient bar and sparkle marks did it too. Removed all of those, gave the tool its own
   colours, and tried three sober fonts: IBM Plex Sans, Source Serif 4, Public Sans.
5. **Torn between two.** Plex Sans felt right for code review; Source Serif felt friendlier. Two
   mixes (sans for the interface, serif for the reviewer's words) felt disjointed. **Chosen: IBM
   Plex Sans throughout.** The friendliness comes from the words.

Then one more question from Agatha: is this "a gamified code review"? No: it's for learning, but
points and streaks would undercut the serious look, reward clicking over fixing, and corrupt the
false-alarm count. Progress is shown instead, from the history (#32).

## What was done

- [`docs/product.md`](../product.md): the person, the moment, the job, the voice, what changes in
  the product because of them, the first version, the design.
- The chosen mockup in `docs/design/`, light and dark.
- New issues: #31 (each finding says what could happen to a user; reviews name what was done well),
  #32 (what you're getting better at).
- Issues #16 to #22 reworded to match; #20 (posting to pull requests) marked for later.
- Decision 011; the explainer updated.

## What I learned

- **Mockups answer "what does it look like" too early.** The first three were well made and wrong,
  because nothing told them who they were for. The useful thing they did was make that gap visible.
- **"Friendly" and "young" are different.** Rounded fonts and pastel bubbles read young. Warmth can
  come from the words while the styling stays plain.
- **Two typefaces can say two things.** Mixing a sans and a serif to get "serious and friendly"
  looked like two products on one page.
- **Product decisions reach the agent.** Writing for juniors means the reviewer has to say what
  could happen to a user and what was done well, so the schema changes (#31) before the first live
  run, so the benchmark measures what people will actually use.

## Questions you could be asked

**Who is it for?**
Developers without a senior engineer nearby (solo, juniors, small teams), just before they open a
pull request.

**Why not just copy GitHub's review screen?**
GitHub's screen is built for a team reviewing someone else's change. This is one person checking
their own work and learning from it; they need explanations and an order to fix things in, not a
diff with comments.

**Why not gamify it?**
Points reward the click, not the fix, and the "not a problem here" answers feed the false-alarm
count, so gaming them would corrupt the measurement. Progress is shown only when the code changes.

**What did the failed designs teach you?**
That I'd skipped a step. Designing before defining the user gave me screens that looked
professional and served nobody in particular.

**Why does a product decision change the agent's output?**
A junior needs to know why a problem matters to a user, and what they did right. The agent has to
say both, so the schema gains two fields. Strengths aren't scored, so the frozen benchmark is
unchanged.
