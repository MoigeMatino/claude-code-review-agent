# 19: The public demo, hosted

Date: 2026-12-28. Closes #50 once the owner connects it on Render.

## In plain words

Anyone can now try second look from a link, without installing anything. The hosted version is
the demo only: a scripted stand-in for Claude reviewing one sample codebase, and it says so on
the page. The server has no API key, so it can't spend money, and it never reads a folder a
visitor names, so it can't show anything but the sample. To review your own code, you still run
it on your own computer.

## The plan

1. A `--public` mode: always the demo, the sample codebase whatever path is sent, no git, nothing
   saved, a cap on reviews running at once.
2. The page says it's a public demo and links to the code.
3. A Docker image with only what the demo reads, and a Render Blueprint.
4. Check it in the built container, not only in tests.

## What was done

- **`review-agent-serve --public`** (`serve_public` in `server.py`):
  - listens on Render's `PORT`, and accepts only its own host name (`RENDER_EXTERNAL_HOSTNAME`,
    set by Render) plus localhost;
  - every review is of `bench/codebases/invoicing`, whatever path is sent, as the whole folder:
    "review the branch" would run git on a visitor's say-so, so `/api/inspect` answers
    "not a repository" without running anything;
  - nothing a visitor does is saved; answers come back `{"saved": false}`;
  - "Your progress" and the past reviews show the made-up history (`make demo-history`'s), written
    to a throwaway file at start, and labelled as made up;
  - at most 10 reviews run at once (a polite "try again in a minute" after that); finished reviews
    beyond 200 are forgotten, so memory can't grow without end;
  - `/health` for Render's check.
- **The origin check compares host names, not schemes.** Behind Render's proxy the browser speaks
  https and the server sees http, so `https://host` never matched `http://host`. Trusting the
  proxy's forwarded headers would fix that, but a client can make those up (tariff-rag learned
  this, build log 05 there). Comparing host names needs no trust at all.
- **The page** shows a public-demo note with a link to the code, a read-only "the sample
  invoicing codebase" in place of the folder box, and hides the promises that describe running it
  yourself.
- **`Dockerfile`**: two stages, Python 3.14, runs as a non-root user. It copies the code, the
  sample codebase and `reports/`, and nothing else: not the answer key, not the other codebases,
  not tests or docs. `.dockerignore` keeps `.env` out of the build context entirely.
- **`render.yaml`**: free plan, Frankfurt, deploys only after CI passes. No environment variables
  at all, on purpose.
- **Tests:** 8 in `tests/test_public.py`, one per rule above, plus the demo note's colours in the
  contrast test. 310 in all.
- **Checked in the container:** built the image, ran it, asked it to review `/etc`: it reviewed
  the sample. Screenshots of the start page, a review and the progress page from the container.

## What I learned

- **Host the demo, not the tool.** The real tool reads folders and spends money; a public server
  must do neither. A demo that's honest about being one shows the product without the risk.
- **`reports/` was empty, and git doesn't keep empty folders.** The image built here and would
  have failed on Render. A README in the folder fixes it and says what goes there.
- **Prefer a check that needs no trust** over a header that has to be trusted.

## Questions you could be asked

**Why not let visitors review their own GitHub repository?**
That needs a real Claude call per visitor: real cost, abuse, and code from strangers. The demo's
job is to show how a review reads. Reviewing real code is what running it locally is for.

**Isn't a scripted demo a bit of a cheat?**
It would be if it pretended otherwise. The page says it's scripted, on every view, and the trust
page says the real reviewer isn't measured yet.

**What stops someone flooding it?**
Each review is a scripted few seconds with no cost; at most 10 run at once, and old ones are
forgotten. The free plan's own limits do the rest.
