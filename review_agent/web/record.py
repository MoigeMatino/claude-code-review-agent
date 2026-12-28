"""Record the public demo's answers, so the hosted page can replay them with no server (#50).

`make recording` runs the real server in its public demo mode (`create_app(public=True)`: the
sample codebase, a scripted Claude, the made-up history) and asks it every question the page can
ask: the review and its steps, the code around each note at every width the page shows, each
made-up past review, each checklist, the progress and trust pages. The answers go to
`static/recording.json`; `static/replay.js` answers the page from it in the browser.

The recording is deterministic (a fixed date, no real timings), so a test can record again and
check the committed file still matches what the server says. Change the server, and that test
says to run `make recording`.

Paths are made relative to this repository, so the recording never holds the folder it was made
in.
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from .. import sample_history
from ..demo import SCRIPT
from ..store import Store
from . import server

OUT = server.STATIC / "recording.json"
RECORDED_AT = datetime(2026, 12, 28, 9, 0, tzinfo=UTC)
STEP_MS = 900  # the replay's pause per step, as the demo's own
WIDER = [3, 12, 40, 200]  # the page's "show me more" widths (app.js)
ROOT = server.BENCH.parent  # the repository


def record() -> dict:
    with tempfile.TemporaryDirectory() as tmp, mock.patch("review_agent.store.now", fixed_now):
        store = Store(Path(tmp) / "demo.db")
        sample_history.write(store, today=RECORDED_AT)
        app = server.create_app(public=True, store=store, demo_delay=0)
        with mock.patch.object(server, "Job", FixedJob), TestClient(app, base_url=LOCAL) as client:
            return _record(client)


LOCAL = "http://127.0.0.1:8765"
JSON = {"origin": LOCAL}


def fixed_now() -> str:
    return RECORDED_AT.isoformat(timespec="seconds")


@dataclass
class FixedJob(server.Job):
    """A job whose start time is the recording's date, not now."""

    def __post_init__(self):
        self.started_at = fixed_now()


def _record(client: TestClient) -> dict:
    rec: dict = {
        "recorded_at": fixed_now(),
        "config": client.get("/api/config").json(),
        "history": client.get("/api/history").json(),
        "progress": client.get("/api/progress").json(),
        "trust": client.get("/api/trust").json(),
        "saved": {},
        "checklists": {},
        "code": {},
    }
    rec["config"]["suggested_path"] = relative(rec["config"]["suggested_path"])

    # The sample review, as the page starts it, and its steps.
    job = client.post("/api/reviews", json={"path": "sample", "cap_usd": 0.5}, headers=JSON).json()
    events = read_events(client, job["id"])
    done = events[-1]["result"]
    done["duration_ms"] = (len(SCRIPT) + 1) * STEP_MS  # as long as the replay takes
    job["path"] = relative(job["path"])
    rec["review"] = {"job": job, "events": events}
    rec["checklists"]["review"] = client.get(f"/api/reviews/{job['id']}/checklist").text
    rec["code"]["review"] = code_for(client, job["id"], done["findings"])

    # Each made-up past review, opened again.
    for past in rec["history"]:
        sid = str(past["saved_id"])
        opened = client.post(f"/api/history/{sid}/open", json={}, headers=JSON).json()
        rec["saved"][sid] = opened
        jid = opened["job"]["id"]
        rec["checklists"][sid] = client.get(f"/api/reviews/{jid}/checklist").text
        rec["code"][sid] = code_for(client, jid, opened["result"]["findings"])
    return rec


def read_events(client: TestClient, job_id: int) -> list[dict]:
    out = []
    with client.stream("GET", f"/api/reviews/{job_id}/events") as response:
        for line in response.iter_lines():
            if line.startswith("data: "):
                out.append(json.loads(line[6:]))
    return out


def code_for(client: TestClient, job_id: int, findings: list[dict]) -> dict:
    """Every code view the page can ask for: each note, at each width, as the page asks."""
    out = {}
    for f in findings:
        span = f["fix_lines"] if f.get("fix_code") else 1
        for around in WIDER:
            query = {"file": f["file"], "line": f["line"], "around": around, "span": span}
            response = client.get(f"/api/reviews/{job_id}/code", params=query)
            key = "|".join(str(query[k]) for k in ("file", "line", "around", "span"))
            out[key] = {"status": response.status_code, "body": response.json()}
    return out


def relative(path: str) -> str:
    try:
        return str(Path(path).relative_to(ROOT))
    except ValueError:
        return path


def main() -> int:
    OUT.write_text(json.dumps(record(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
