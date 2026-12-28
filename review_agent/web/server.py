"""review-agent-serve: the review page, on this computer only.

One page and a small JSON API. A review runs in the background; its progress streams to the page
as server-sent events. Finished reviews and your answers are saved to a SQLite file on this
computer (review_agent/store.py); the page's history still lists only this session's (#19).

Safety, because this server can start reviews that cost money and read local folders:
- it listens on 127.0.0.1 only, never on the network;
- it answers only requests addressed to localhost (blocks DNS rebinding);
- it starts a review only from a JSON request with no foreign Origin, so a web page you visit
  can't start one behind your back;
- it runs only read-only git commands, with the repository's own programs (fsmonitor, external
  diff) switched off, to find what a branch changes;
- it shows code only from files a finished review cited, inside the reviewed folder, under the
  same rules as the agent's own guard. Browsers don't let another site read these answers.

With --public (the hosted demo, #50) it listens on the network, but only as the demo: a
scripted Claude, no API key, and every review is of the sample codebase whatever path is sent.
No git runs, nothing a visitor does is saved, and only a few reviews run at once.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import os
import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..agent import DEFAULT_BUDGET_USD, DEFAULT_MODEL, ReviewResult, review
from ..bench import REPORTS
from ..changes import ChangesError, changes
from ..checklist import GROUPS, to_markdown
from ..demo import DEMO_MODEL, make_demo_query
from ..findings import MAX_FIX_LINES
from ..freeze import BENCH
from ..guard import check_tool_call
from ..lessons import LESSONS
from ..progress import progress
from ..sample_history import write as write_sample_history
from ..store import ANSWERS, Store, StoreError, default_path, now
from ..trust import trust

STATIC = Path(__file__).parent / "static"
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MIN_CAP, MAX_CAP = 0.05, 5.00
LOCAL_HOSTS = ["127.0.0.1", "localhost"]
MAX_AROUND = 200  # lines either side of the cited line
MAX_FILE_BYTES = 1_000_000
SAMPLE = BENCH / "codebases" / "invoicing"  # the one folder the public demo reviews
MAX_RUNNING = 10  # public demo: reviews running at once
MAX_JOBS = 200  # public demo: reviews kept in memory; the oldest finished ones are forgotten


class ReviewRequest(BaseModel):
    path: str
    cap_usd: float = DEFAULT_BUDGET_USD
    scope: Literal["changes", "folder"] = "changes"  # what the branch changes, or everything
    base: str | None = None  # the branch to compare with; default main, else master


class AnswerRequest(BaseModel):
    answer: Literal[ANSWERS]  # got, later or nope


class InspectRequest(BaseModel):
    path: str
    base: str | None = None


@dataclass
class Job:
    id: int
    path: str
    cap_usd: float
    events: list[dict] = field(default_factory=list)
    result: ReviewResult | None = None
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    branch: dict | None = None  # what the branch changes, when only that is reviewed
    saved_id: int | None = None  # the review's id in the store, once saved
    started_at: str = field(default_factory=now)

    def add(self, event: dict) -> None:
        self.events.append(event)
        self.changed.set()

    def summary(self) -> dict:
        r = self.result
        return {
            "id": self.id,
            "path": self.path,
            "cap_usd": self.cap_usd,
            "status": r.status if r else "running",
            "findings": len(r.findings) if r else None,
            "cost_usd": r.cost_usd if r else None,
            "branch": self.branch,
            "saved_id": self.saved_id,
            "started_at": self.started_at,
        }


def create_app(
    review_fn=review,
    *,
    demo: bool = False,
    model: str = DEFAULT_MODEL,
    store: Store | None = None,
    reports: Path = REPORTS,
    public: bool = False,
    public_hosts: Sequence[str] = (),
) -> FastAPI:
    """The app. `review_fn` is injected so tests (and demo mode) never call Claude.

    With no `store`, nothing is saved. `public` is the hosted demo: always demo mode, always the
    sample codebase, and the store (the made-up history) is only read.
    """
    demo = demo or public
    app = FastAPI(title="second look", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*LOCAL_HOSTS, *public_hosts])
    jobs: dict[int, Job] = {}
    ids = itertools.count(1)
    tasks: set[asyncio.Task] = set()  # keep a reference so running reviews aren't collected

    if demo:
        demo_query = make_demo_query()

        async def run_review(path, **kw):
            return await review_fn(path, query_fn=demo_query, model=DEMO_MODEL, **kw)
    else:

        async def run_review(path, **kw):
            return await review_fn(path, model=model, **kw)

    async def run(job: Job) -> None:
        def progress(line: str) -> None:
            job.add({"type": "progress", "text": line})

        files = job.branch["files"] if job.branch else None
        try:
            job.result = await run_review(
                job.path, budget_usd=job.cap_usd, on_progress=progress, files=files
            )
        except Exception as exc:  # never leave a page waiting on a review that died
            job.result = ReviewResult(status="error", error=f"{type(exc).__name__}: {exc}")
        if store and not public:
            try:
                job.saved_id = await asyncio.to_thread(
                    store.save_review,
                    job.result,
                    job.path,
                    job.branch,
                    started_at=job.started_at,
                    cap_usd=job.cap_usd,
                )
            except Exception as exc:  # the review still shows; only saving failed
                print(f"Couldn't save review {job.id}: {exc}", file=sys.stderr)
        job.add({"type": "done", "result": job.result.to_dict(), "saved": job.saved_id is not None})

    @app.get("/")
    @app.get("/progress")
    @app.get("/trust")
    async def page() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    @app.get("/api/config")
    async def config() -> dict:
        return {
            "demo": demo,
            "public": public,
            "model": DEMO_MODEL if demo else model,
            "default_cap_usd": DEFAULT_BUDGET_USD,
            "min_cap_usd": MIN_CAP,
            "max_cap_usd": MAX_CAP,
            # In demo mode, suggest the codebase the sample review is about.
            "suggested_path": str(BENCH / "codebases" / "invoicing") if demo else "",
            "lessons": LESSONS,
            "groups": GROUPS,  # the page and the checklist group findings the same way
        }

    # The origin check runs before the body is read, so a foreign request gets a plain refusal.
    @app.post("/api/reviews", status_code=201, dependencies=[Depends(check_same_origin)])
    async def start(body: ReviewRequest) -> dict:
        if not MIN_CAP <= body.cap_usd <= MAX_CAP:
            raise HTTPException(400, f"The cap must be between ${MIN_CAP:.2f} and ${MAX_CAP:.2f}.")
        if public:
            # Never a visitor's path: the sample, the whole folder, no git.
            if sum(1 for j in jobs.values() if j.result is None) >= MAX_RUNNING:
                raise HTTPException(
                    503, "A lot of people are trying it right now. Try again in a minute."
                )
            folder, scope = SAMPLE, "folder"
            forget_old(jobs)
        else:
            folder, scope = Path(body.path).expanduser(), body.scope
        if not folder.is_dir():
            raise HTTPException(400, f"There's no folder at {body.path}.")
        job = Job(next(ids), str(folder.resolve()), body.cap_usd)
        if scope == "changes":
            branch = await asyncio.to_thread(read_changes, folder, body.base)
            if branch and branch["files"]:
                job.branch = branch
        jobs[job.id] = job
        task = asyncio.create_task(run(job))
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return job.summary()

    # What the folder's branch changes, so the page can say so before a review starts.
    @app.post("/api/inspect", dependencies=[Depends(check_same_origin)])
    async def inspect(body: InspectRequest) -> dict:
        if public:
            return {"repo": False}  # no git on a visitor's say-so
        folder = Path(body.path).expanduser()
        if not folder.is_dir():
            raise HTTPException(400, f"There's no folder at {body.path}.")
        branch = await asyncio.to_thread(read_changes, folder, body.base)
        return {"repo": branch is not None, **(branch or {})}

    @app.get("/api/reviews")
    async def history() -> list[dict]:
        return [j.summary() for j in sorted(jobs.values(), key=lambda j: -j.id)]

    @app.get("/api/reviews/{job_id}/events")
    async def events(job_id: int) -> StreamingResponse:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "No such review.")

        async def stream():
            sent = 0
            while True:
                while sent < len(job.events):
                    event = job.events[sent]
                    sent += 1
                    yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
                    if event["type"] == "done":
                        return
                job.changed.clear()
                if sent == len(job.events):
                    await job.changed.wait()

        return StreamingResponse(stream(), media_type="text/event-stream")

    # How much to trust the reviewer: the benchmark reports, as they are; or "not measured yet".
    @app.get("/api/trust")
    async def how_far() -> dict:
        return await asyncio.to_thread(trust, reports)

    # What you're getting better at, from saved reviews of your changes. Quiet until there's enough.
    @app.get("/api/progress")
    async def getting_better() -> dict:
        history = await asyncio.to_thread(store.branch_history) if store else []
        return progress(history)

    # Your recent reviews: saved ones, newest first; this session's if nothing is saved.
    @app.get("/api/history")
    async def recent() -> list[dict]:
        if not store:
            return [j.summary() for j in sorted(jobs.values(), key=lambda j: -j.id)]
        return [
            {
                "saved_id": r["id"],
                "path": r["folder"],
                "branch": {"branch": r["branch"], "base": r["base"], "count": r["files_changed"]}
                if r["branch"]
                else None,
                "status": r["status"],
                "findings": r["findings"],
                "cost_usd": r["cost_usd"],
                "cap_usd": r["cap_usd"],
                "started_at": r["started_at"],
            }
            for r in await asyncio.to_thread(store.recent)
        ]

    # Open a saved review again, as it was, with your answers.
    @app.post("/api/history/{saved_id}/open", dependencies=[Depends(check_same_origin)])
    async def reopen(saved_id: int) -> dict:
        saved = await asyncio.to_thread(store.load, saved_id) if store else None
        if not saved:
            raise HTTPException(404, "There's no saved review with that number.")
        job = Job(next(ids), saved["folder"], saved["cap_usd"] or DEFAULT_BUDGET_USD)
        job.result, job.branch = saved["result"], saved["branch"]
        job.saved_id, job.started_at = saved_id, saved["started_at"]
        job.add({"type": "done", "result": job.result.to_dict(), "saved": True})
        jobs[job.id] = job
        return {
            "job": job.summary(),
            "result": job.result.to_dict(),
            "answers": {str(k): v for k, v in saved["answers"].items()},
        }

    # The review as a Markdown checklist, grouped as the page groups it, with your answers.
    @app.get("/api/reviews/{job_id}/checklist")
    async def checklist(job_id: int) -> PlainTextResponse:
        job = jobs.get(job_id)
        if not job or not job.result:
            raise HTTPException(404, "No such finished review.")
        answers = (
            await asyncio.to_thread(store.answers, job.saved_id)
            if store and job.saved_id is not None
            else {}
        )
        text = to_markdown(
            job.result,
            folder=job.path,
            branch=job.branch,
            cap_usd=job.cap_usd,
            answers=answers,
            when=job.started_at,
        )
        return PlainTextResponse(text, media_type="text/markdown; charset=utf-8")

    # Your answer to one note: saved, and replaced if you answer again.
    @app.put("/api/reviews/{job_id}/answers/{position}", dependencies=[Depends(check_same_origin)])
    async def answer(job_id: int, position: int, body: AnswerRequest) -> dict:
        job = jobs.get(job_id)
        if public and job:
            return {"saved": False}  # visitors share the demo; nothing they do is kept
        if not job or job.saved_id is None:
            raise HTTPException(404, "This review isn't saved, so answers can't be either.")
        try:
            await asyncio.to_thread(store.answer, job.saved_id, position, body.answer)
        except LookupError:
            raise HTTPException(404, "There's no such note in this review.") from None
        return {"saved": True}

    @app.get("/api/reviews/{job_id}/code")
    async def code(job_id: int, file: str, line: int, around: int = 3, span: int = 1) -> dict:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "No such review.")
        if not job.result or job.result.status != "ok":
            raise HTTPException(404, "This review has no code to show.")
        if file not in {f.file for f in job.result.findings}:
            raise HTTPException(404, "That file isn't part of this review.")
        return excerpt(Path(job.path), file, line, around, span)

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def forget_old(jobs: dict[int, Job]) -> None:
    """Keep at most MAX_JOBS reviews in memory, forgetting the oldest finished ones."""
    for job_id in sorted(jobs):
        if len(jobs) < MAX_JOBS:
            return
        if jobs[job_id].result is not None:
            del jobs[job_id]


def excerpt(root: Path, file: str, line: int, around: int = 3, span: int = 1) -> dict:
    """Lines `line` to `line + span - 1` of `file`, with `around` lines either side.

    Read from disk now, under the agent's own guard rules. `span` is how many lines a fix replaces.
    """
    if not 1 <= span <= MAX_FIX_LINES:
        raise HTTPException(400, f"span must be from 1 to {MAX_FIX_LINES}.")
    root = root.resolve()
    refused = check_tool_call(root, "Read", {"file_path": file})
    if refused:
        raise HTTPException(403, f"I can't show that file: {refused}.")
    target = (root / file).resolve()
    if not target.is_file():
        raise HTTPException(404, "I can't find that file any more. Has it moved?")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise HTTPException(413, "That file is too big to show here.")
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    last = line + span - 1
    if not 1 <= line <= last <= len(lines):
        raise HTTPException(409, "That line isn't in the file any more: it may have changed.")
    around = max(0, min(around, MAX_AROUND))
    start, end = max(1, line - around), min(len(lines), last + around)
    return {
        "file": file,
        "line": line,
        "span": span,
        "start": start,
        "end": end,
        "total": len(lines),
        "lines": lines[start - 1 : end],
    }


def read_changes(folder: Path, base: str | None) -> dict | None:
    """The branch's changes as the page shows them; a plain refusal for an unknown base."""
    try:
        found = changes(folder, base)
    except ChangesError as err:
        raise HTTPException(400, str(err)) from None
    return found.to_dict() if found else None


def check_same_origin(request: Request) -> None:
    """Refuse anything a web page on another site could send: forms and foreign origins."""
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise HTTPException(415, "Send JSON.")
    # Host names only: behind the hosted demo's HTTPS proxy the server itself sees plain http,
    # and trusting forwarded headers to say otherwise would let a client make them up.
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403, "Reviews can only be started from this page.")


def main(argv: Sequence[str] | None = None, run_server=None) -> int:
    parser = argparse.ArgumentParser(
        prog="review-agent-serve", description="Open the review page on this computer."
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--demo", action="store_true", help="a scripted Claude: no API key, no cost, sample review"
    )
    parser.add_argument(
        "--db", type=Path, help="where to save reviews and answers (default: ~/.local/share/...)"
    )
    parser.add_argument("--no-save", action="store_true", help="save nothing")
    parser.add_argument(
        "--reports", type=Path, default=REPORTS, help="where the benchmark reports are"
    )
    parser.add_argument(
        "--public",
        action="store_true",
        help="the hosted demo: listens on the network, sample codebase only, saves nothing",
    )
    args = parser.parse_args(argv)
    if args.public:
        return serve_public(args, run_server)
    store = None
    if not args.no_save:
        try:
            store = Store(args.db or default_path(demo=args.demo))
        except (StoreError, sqlite3.Error, OSError) as err:
            print(f"Can't save reviews: {err}", file=sys.stderr)
            return 1
    app = create_app(demo=args.demo, model=args.model, store=store, reports=args.reports)
    note = " (demo: no Claude, no cost)" if args.demo else ""
    print(f"Review page: http://{HOST}:{args.port}{note}. Ctrl+C to stop.")
    if store:
        print(f"Saving reviews and your answers to {store.path}")
        if args.demo:
            print("Look inside: make demo-db")
    else:
        print("Saving nothing (--no-save).")
    if run_server is None:
        import uvicorn

        run_server = uvicorn.run
    run_server(app, host=HOST, port=args.port, log_level="warning")
    return 0


def serve_public(args, run_server=None) -> int:
    """The hosted demo (#50). Render sets PORT and RENDER_EXTERNAL_HOSTNAME; no API key exists."""
    port = int(os.environ.get("PORT", args.port))
    hosts = [h for h in os.environ.get("SECOND_LOOK_HOSTS", "").split(",") if h.strip()]
    if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
        hosts.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
    # The made-up history, in a throwaway file, so "Your progress" has something to show.
    store = Store(Path(tempfile.mkdtemp(prefix="second-look-")) / "demo.db")
    write_sample_history(store)
    app = create_app(public=True, store=store, reports=args.reports, public_hosts=hosts)
    print(f"Public demo on port {port} for {', '.join([*LOCAL_HOSTS, *hosts])}.")
    if run_server is None:
        import uvicorn

        run_server = uvicorn.run
    # No proxy headers: nothing here needs the client's address or scheme (see check_same_origin).
    run_server(app, host="0.0.0.0", port=port, log_level="warning", proxy_headers=False)
    return 0
