# 19: The public demo, with no server

Date: 2026-12-28. Closes #50. Live at https://code-review-agent-xi.vercel.app

## In plain words

Anyone can now try second look from a link, without installing anything. The hosted version is
the demo: a scripted stand-in for Claude reviewing one sample codebase, and it says so on the
page. It has no server behind it at all. The demo's answers were recorded once from the real
program, and the page plays them back in your browser. So it loads instantly, never sleeps,
can't spend money and can't read anything. To review your own code, you still run it on your own
computer.

## The plan, and how it changed

The first version (pull request #51, merged) hosted the demo on Render, as a `--public` server mode with
a Docker image. The owner pointed out that Render's free plan sleeps after 15 quiet minutes, so
the first visitor waits about a minute. Moving the server to Vercel wouldn't fix it: Vercel runs
Python as short-lived functions that forget everything between requests, and the page starts a
review in one request and streams its steps in another.

The better answer: the public demo is scripted, so every answer is known in advance. Record them
once; replay them in the page. No server means nothing to wake, nothing to pay for and nothing to
attack. The server mode stayed, without its hosting parts, because it's what makes the recording.

## What was done

- **`create_app(public=True)`**: the demo as the public sees it. Every review is of
  `bench/codebases/invoicing`, whatever path is sent, as the whole folder; `/api/inspect` answers
  "not a repository" without running git; nothing is saved; "Your progress" and the past reviews
  are the made-up history, labelled as made up.
- **`make recording`** (`review_agent/web/record.py`) runs that app in-process and asks it every
  question the page can ask: the review and its seven steps, the code around each note at each
  width "Show me more" offers, each made-up past review reopened, each checklist, the progress
  and trust pages. It writes `static/recording.json` (54 KB). A fixed date and no real timings
  make it the same every time; paths are made relative, so it never holds the folder it was made
  in.
- **`static/replay.js`** stands in for `fetch` and `EventSource` and answers from the recording.
  The steps arrive 0.9 seconds apart, as in `make demo`. Answers come back "not saved".
- **`scripts/static-site.sh`** copies the page into `site/` and adds `replay.js` before
  `app.js`. The local server's page never loads it.
- **`vercel.json`**: runs that script, serves `site/`, sends `/progress` and `/trust` to the page,
  and sets security headers, including a Content-Security-Policy that allows only the site's own
  scripts, styles and requests.
- **The page** shows a public-demo note linking to the code, "the sample invoicing codebase" in
  place of the folder box, and hides the promises that describe running it yourself.
- **A favicon**: the page never had one; a public site should.
- **Tests (9 in `tests/test_public.py`):** the public rules; **the committed recording equals a
  fresh one** (change the server and the test says to run `make recording`); the recording covers
  every note at every width and every past review; it holds no home folder; the build puts
  `replay.js` first; Vercel serves only the build. 311 in all.
- **Checked in a browser:** built the site, served it with the same headers Vercel will send, and
  drove it in headless Chrome: a review with its steps, the walk-through, "Show me more", the next
  note, the checklist, a reopened past review, progress and trust. No errors, nothing blocked.

- **Checked live:** the same headless Chrome walk against the Vercel site: every view works from
  the recording, the security headers are sent, `/api/...` doesn't exist there (404), and no
  errors.

## What I learned

- **Host the demo, not the tool.** The real tool reads folders and spends money; a public page
  must do neither.
- **If the answers are known, you don't need a server.** A recording is faster, free and has
  nothing to attack. The test that re-records keeps it honest.
- **Make recordings deterministic.** A fixed clock and no measured timings let a test compare
  byte for byte.
- **Listen to the first-visit experience.** "Render takes a while to start" was the right
  objection; the fix was a different design, not a different host.

## Questions you could be asked

**Isn't a recorded demo a bit of a cheat?**
It would be if it pretended otherwise. The page says it's scripted, on every view, and the trust
page says the real reviewer isn't measured yet. The recording is made by the real server code, and
a test fails if they drift apart.

**Why not let visitors review their own GitHub repository?**
That needs a real Claude call per visitor: real cost, abuse, and code from strangers. The demo's
job is to show how a review reads.

**Why Vercel and not GitHub Pages?**
Either serves static files. Vercel also sends the security headers from `vercel.json` and maps
`/progress` and `/trust` to the page; GitHub Pages can do neither.
