# 14: Your recent reviews, and the review as a checklist

Date: 2026-12-28. Closes #19.

## In plain words

Your recent reviews are now listed on the start page, and you can open any of them again, even
after closing everything: the notes, the code around each line and your answers come back as you
left them. Any review can be copied as a Markdown checklist, to work through or to paste into a
pull request description. A review that stopped at your spending cap says so, in the list, on its
page and in the checklist: an unfinished review is never shown as a clean one.

## Plan

Issue #19. Some of it was already there: the cap is set on the first screen, and the model, cost
and time sign every review. What was missing:

- A history that survives a restart, with each review opening again.
- A stopped review saying so everywhere, with its cap.
- The review as a Markdown checklist that matches the page.

## What was done

- **The saved file gets version 2:** a `cap_usd` column on reviews, so a stopped review can name
  its cap. A version 1 file is moved up in place when the server opens it, keeping its reviews.
  This is the first real use of the schema version recorded in #18.
- **`Store.recent()` and `Store.load()`:** the latest reviews for the list; one review whole
  (result, folder, branch, cap, answers) to open again.
- **`review_agent/checklist.py`:** the groups ("Before your pull request", "Worth fixing", "When
  you have time") now live here only. The page reads them from the server, so the checklist can't
  drift from what the page shows. The checklist lists each note with its place, impact and fix,
  and the fix as code when there is one. Notes left for later are marked; notes answered "Not a
  problem here" move to their own section. It names only the folder, never its full path, which
  would put your home folder in a pull request. A stopped review says it didn't finish and lists
  nothing.
- **The server:** `GET /api/history` (saved reviews, or this session's when nothing is saved),
  `POST /api/history/{id}/open` (same-origin only), and `GET /api/reviews/{id}/checklist`.
- **The page:**
  - "Your recent reviews" on the start page, each with its date and "Open →". A stopped one reads
    "stopped at your $0.50 cap, not finished".
  - A reopened review says "On December 28, reviewed by…".
  - "Copy as a checklist" and "Save as Markdown" sit beside the overview, and the copy button is
    also on the last screen. If the browser won't copy, the page saves a file instead and says so.
- **17 new tests, 237 in all.** They cover:
  - the migration from a version 1 file;
  - load and recent;
  - the checklist's order, answers, fix code and folder name;
  - a stopped review never looking clean;
  - the history, reopening (including that its code view works) and refusals;
  - the page's groups coming from the server.

## How it was checked

- `make check`: 237 pass, lint and format clean.
- `make demo` in headless Chrome:
  1. A review, answered "Later" and "Not a problem here".
  2. The server restarted.
  3. The review reopened from the list, with both answers back and "Carry on →".
  4. The checklist fetched after the restart, with both answers in it.

## What I learned

- **One source for anything two places show.** The groups were written in the page's script. A
  checklist built from a second copy would match until someone changed one of them.
- **Check what an export carries out of the computer.** The first checklist named the whole path,
  including the home folder. Fine on screen; not in a pull request description.
- **Version the schema from the first day.** Adding the cap took one line in a list of
  migrations, and a test proves an older file moves up with its reviews intact.
- **A test that accepts any answer proves nothing.** My first reopen test accepted 200, 404 or
  409 from the code view, and "no such review" is also a 404. It now puts a real file in place
  and expects the lines.

## Questions you could be asked

**Why Markdown?**
It pastes into GitHub, GitLab and most chat tools as a real checklist, and it's still readable as
plain text.

**Why doesn't "Got it" tick the box?**
"Got it" means you read the note, not that you fixed it. The boxes are for you to tick when you
have.

**What happens to an old saved file?**
The server moves it to the new version when it opens it: one added column, no reviews lost. A test
builds a version 1 file and checks this.
