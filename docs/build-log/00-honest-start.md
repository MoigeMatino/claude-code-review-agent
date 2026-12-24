# 00: An honest starting point

Date: 2026-12-24.

## In plain words

This project was described, in its README and on my site, as a working code review agent. When we
opened it, it was a scaffold: no agent yet, and a command that only answers "pong". Before
building anything, the README now says so, and the plan for the rebuild is written down.

## Plan

The full plan is in [docs/plan.md](../plan.md): rebuild in Python, measure against planted bugs,
run live once API billing is in place, then a review UI.

## What was done

- A status note at the top of the README: being rebuilt, what exists today, and where the plan is.
- `docs/plan.md`: the approved plan.
- `.gitignore` for `node_modules/`, `dist/`, `.env` and Python caches, which were sitting untracked.
  Three other untracked files on the laptop (an empty agent class, its types, a lockfile) were
  left out of the commit: local work, not part of this change.
- The personal site's card now says "building", with what it will do (site pull request #68).

## What was learned

A README is a claim. This one promised features that didn't exist, and the gap was only visible by
reading the code. Status goes first, and it says what's true today.

## Questions you could be asked

- **Why rebuild in Python?** Only 56 lines of TypeScript existed, and Python is what I build
  backends in; the Claude Agent SDK supports both.
- **How will you know it's any good?** Plant bugs on purpose, with the answers written down before
  the first run, and count what it catches and what it gets wrong.
