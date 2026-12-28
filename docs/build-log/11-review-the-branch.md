# 11: Review the change, not the folder

Date: 2026-12-28. Closes #37.

## In plain words

You open a pull request for a branch, not for a whole project. The reviewer now asks git what
your branch changes and looks at those files first. The page tells you before you start:
"invoice-coupons → main · 2 files". You can choose another branch to compare with, or ask for the
whole folder. Looking only at what changed is closer to what a colleague would review, and it costs
less, because the agent reads fewer files.

## Plan

Issue #37. The product is for the moment before a pull request (`docs/product.md`), but the agent
reviewed whatever folder it was given.

- Ask git which files the branch changes against `main` (or `master`, or a branch you choose),
  counting uncommitted and new files, since they'll be in the pull request too.
- Run only read-only git, and never let the repository make git run its own programs.
- Tell the agent the list, and keep the whole folder in reach for context.
- Show it on the page before the review starts; offer "The whole folder" as the other choice.
- Fall back to the whole folder, saying so, when there's no repository, no main or no changes.

## What was done

- **`review_agent/changes.py`** asks git four read-only questions: is this a repository with a
  commit, what branch is checked out, which local branches exist, and which files differ from where
  the branch left the base (the merge base), plus new files git doesn't ignore. Deleted files are
  left out: there's nothing to read. Paths are relative to the folder you point at, so reviewing
  a subfolder lists only its files. The list stops at 200.
- **Safety:** a repository's own config can name programs for git to run (`core.fsmonitor`). Every
  git command switches that off, never prompts, and gives up after 10 seconds. A test sets an
  fsmonitor that would leave a marker file and checks it isn't there; with the protection removed,
  the marker appears, so the test can fail.
- **The prompt** lists the changed files and asks the agent to review those, reading other files
  only to understand the change, and to report problems elsewhere only if the change causes them.
  File names with control characters are left out of the list, so a file named with a line
  break can't add instructions.
- **The command line:** `--changes` reviews only the branch's changes, against main; `--base`
  chooses the branch. It prints `invoice-coupons → main · 2 files`, or says why it is reviewing the
  whole folder. An unknown base stops before any review, so nothing is spent.
- **The page:** typing a folder asks the server (`POST /api/inspect`) what the branch changes. If
  there are changes, it offers "What this branch changes: invoice-coupons → main · 2 files" (the
  base is a drop-down) or "The whole folder". Otherwise it says in one line why it will look at all
  of it. The working screen says "I'm reading your changes…", and the top bar and history show the
  branch.
- **26 new tests, 190 in all,** using real git in throwaway repositories: committed, uncommitted
  and new files; deleted and ignored files; work on main itself; a subfolder; master; no base; a
  chosen base; an unknown base; the 200 limit; the fsmonitor test; the prompt; the command line;
  the server endpoint, its same-origin check, and both scopes.

## How it was checked

- `make check`: 190 pass, lint and format clean.
- `make demo` in headless Chrome on a sample repository with a branch, and on the invoicing
  benchmark folder (no changes there, so it says it will read the whole folder): light, dark and
  phone (`docs/design/serve-demo-start-branch*.png`).

## What I learned

- **Test against the real tool.** Faking git would have hidden the first bug: `for-each-ref` ends
  each name with a newline, so "main" came back as "\nmain" and no base was ever found. Throwaway
  repositories caught it at once.
- **A folder you review is not a folder you trust.** Reading what a branch changes sounds harmless,
  but git can run programs named in the repository's own config. The fix is one setting; finding
  that it was needed was the work.
- **Prove a safety test can fail.** I switched the protection off once and watched the marker
  appear. A test that passes either way protects nothing.
- **Say why you fell back.** "No changes on this branch against main, so I'll look at the whole
  folder" is one line, and it saves a confused user.

## Questions you could be asked

**Why not send the diff instead of the file list?**
A diff shows lines without what's around them, and the agent would read the files anyway to judge
them. The list points it at the right files; the guard-checked tools let it read as much as it
needs. Sending diffs could come later if cost shows it's worth it.

**Does this change the benchmark?**
No. The benchmark codebases aren't git branches, and `review-bench` reviews the whole folder as
before. Reviewing changes is a new path for real use.

**Why compare with the merge base and not with main itself?**
If main moved on after you branched, comparing with main would show its new work as your changes.
The merge base is where your branch started, which is what a pull request compares against.

**What if the branch touches 500 files?**
The list stops at 200 and the page shows the real count. A change that size is probably better
split up, which is advice the reviewer could give itself.
