# 17: Keyboard, both themes, phones

Date: 2026-12-28. Closes #22.

## In plain words

second look should work for someone who never touches a mouse, reads in dark mode, or checks a
review on a phone. Three colours were a little too faint to read comfortably, so they're darker
now, and a test checks every text colour so it can't slip back. In the walk-through you can now
press G (got it), L (later), N (not a problem here) or Esc (back to the overview). The keys are
shown on the buttons on a computer and hidden on a phone.

## The plan

1. Measure contrast for every colour pair, in both themes, with a test rather than by eye.
2. Single keys for the three answers, without breaking typing or browser shortcuts.
3. Walk every view with Tab and Shift+Tab: visible focus, no traps.
4. Check motion: nothing moves for people who ask the system for less.
5. Screenshots: light and dark, desktop and phone.

## What was done

- **Contrast test.** `tests/test_contrast.py` reads the colours straight from `app.css` and
  checks 21 text pairs at 4.5:1 and 4 coloured marks at 3:1, in both themes (51 checks). It found
  three failures: the faint grey (line numbers, finished steps) in both themes, and the amber
  "Worth fixing" chip text in light. Each was moved the smallest step that passes:
  - light faint `#80878d` → `#666c71`
  - light amber `#a16207` → `#9c5f07`
  - dark faint `#858c93` → `#898f96`
- **Answered notes** were drawn at 75% opacity, which faded their text below 4.5:1. They get a
  sunk background instead; their chips turn white so they still read as chips.
- **Keys in the walk-through.** G, L, N and Esc. Each button says so with `aria-keyshortcuts`, so
  screen readers announce it; the visible `<kbd>` hints are `aria-hidden` and hidden on touch
  screens. Keys never fire while you're typing in a field or holding Ctrl, Alt or Cmd, and a held
  key doesn't repeat. A test checks the keys, the buttons and the script agree.
- **Keyboard walk.** A script drove headless Chrome through the start page, overview,
  walk-through and ready screen with Tab: every stop has a visible outline, focus cycles back to
  the top in each view (no traps), Shift+Tab goes back, and G → L → Esc → N reached the ready
  screen with the right answers. The skip link now says "Skip to the main content", since the
  start page has no review yet.
- **Motion.** The one animation (the pulsing step) already stopped under
  `prefers-reduced-motion`. Nothing else moves.
- Screenshots retaken: walk-through in light and dark, desktop and phone. 298 tests.

## What I learned

- **Measure contrast; don't eyeball it.** All three failures looked fine in screenshots. A ratio
  is a number a test can hold.
- **Opacity is a contrast bug in disguise.** Fading a whole card fades its text too.
- **"No mouse" isn't "touch".** Headless Chrome reports `hover: none`, like a phone, so a hint
  hidden on `hover: none` vanished from desktop screenshots too. `pointer: coarse` says what was
  meant: the main pointer is a finger.
- **Single-key shortcuts need guards.** Never while typing, never with a modifier, announced to
  screen readers. Without those, they help some people and trap others.

## Questions you could be asked

**Why single letters instead of Ctrl shortcuts?**
The walk-through repeats the same three choices for each note. One key is fastest, and Ctrl
combinations belong to the browser.

**Couldn't a single-key shortcut fire by accident?**
Only in the walk-through, never in a field, and each answer can be changed from the overview
("Look again"). WCAG allows single-key shortcuts when they're scoped like this.

**How do you know the contrast is right in dark mode?**
The same test runs on both themes' colours, from the stylesheet the page actually loads.
