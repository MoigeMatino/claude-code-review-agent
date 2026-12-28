"""The public demo (#50): the sample only, no git, nothing saved. Recorded, then replayed."""

import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from review_agent import sample_history
from review_agent.store import Store
from review_agent.web import record, server
from tests.test_web import LOCAL, events, fake_review


@pytest.fixture
def public_app():
    opened = []

    def make(review_fn=None, store=None):
        app = server.create_app(review_fn or fake_review(), public=True, store=store)
        client = TestClient(app, base_url=LOCAL)
        opened.append(client.__enter__())
        return client

    yield make
    for client in opened:
        client.__exit__(None, None, None)


def start(client, path="/etc", scope="changes"):
    body = {"path": path, "cap_usd": 0.5, "scope": scope}
    return client.post("/api/reviews", json=body, headers={"origin": LOCAL})


def test_every_review_is_of_the_sample_whatever_path_is_sent(public_app):
    review_fn = fake_review()
    client = public_app(review_fn)
    for path in ["/etc", "~", "../../", "/does/not/exist"]:
        job = start(client, path).json()
        assert job["path"] == str(server.SAMPLE.resolve())
        assert job["branch"] is None  # no git, even when "changes" was asked for
        events(client, job["id"])
    assert {c["path"] for c in review_fn.calls} == {str(server.SAMPLE.resolve())}


def test_it_is_always_the_demo(public_app):
    config = public_app().get("/api/config").json()
    assert config["demo"] and config["public"]
    assert config["model"] == server.DEMO_MODEL


def test_no_git_runs_on_a_visitors_say_so(public_app, monkeypatch):
    monkeypatch.setattr(server, "read_changes", lambda *a: pytest.fail("git ran"))
    response = public_app().post("/api/inspect", json={"path": "/"}, headers={"origin": LOCAL})
    assert response.json() == {"repo": False}


def test_nothing_a_visitor_does_is_saved(public_app, tmp_path):
    store = Store(tmp_path / "demo.db")
    sample_history.write(store)
    before = store.recent(limit=100)
    saved_id = before[0]["id"]
    answers_before = store.answers(saved_id)
    client = public_app(store=store)
    job = start(client).json()
    events(client, job["id"])
    put = client.put(
        f"/api/reviews/{job['id']}/answers/0", json={"answer": "got"}, headers={"origin": LOCAL}
    )
    assert put.json() == {"saved": False}
    # A reopened made-up review takes answers on screen, but they aren't written either.
    opened = client.post(f"/api/history/{saved_id}/open", json={}, headers={"origin": LOCAL})
    client.put(
        f"/api/reviews/{opened.json()['job']['id']}/answers/0",
        json={"answer": "nope"},
        headers={"origin": LOCAL},
    )
    assert store.recent(limit=100) == before
    assert store.answers(saved_id) == answers_before


# --- The recording the hosted page replays ---


def test_the_committed_recording_is_what_the_server_says_now():
    committed = json.loads(record.OUT.read_text())
    assert committed == record.record(), "The demo changed: run `make recording` and commit it."


def test_the_recording_answers_every_question_the_page_can_ask():
    rec = json.loads(record.OUT.read_text())
    assert record.WIDER == json.loads(
        (server.STATIC / "app.js").read_text().split("const WIDER = ")[1].split(";")[0]
    ), "The page's widths changed: update record.WIDER and run `make recording`."
    findings = rec["review"]["events"][-1]["result"]["findings"]
    assert findings and len(rec["code"]["review"]) == len(findings) * len(record.WIDER)
    assert all(v["status"] == 200 for v in rec["code"]["review"].values())
    assert (
        set(rec["saved"])
        == set(rec["checklists"]) - {"review"}
        == {str(r["saved_id"]) for r in rec["history"]}
    )
    assert [e["type"] for e in rec["review"]["events"]][-1] == "done"


def test_the_recording_holds_nothing_from_the_computer_it_was_made_on():
    text = record.OUT.read_text()
    assert str(record.ROOT) not in text
    assert "/home/" not in text and "/Users/" not in text
    assert json.loads(text)["review"]["job"]["path"] == "bench/codebases/invoicing"


def test_the_static_site_loads_replay_before_the_page(tmp_path):
    out = tmp_path / "site"
    subprocess.run(["sh", "scripts/static-site.sh", str(out)], check=True, cwd=record.ROOT)
    html = (out / "index.html").read_text()
    assert html.index("/static/replay.js") < html.index("/static/app.js")
    assert (out / "static" / "recording.json").is_file()
    # The page the local server serves never replays.
    assert "replay.js" not in (server.STATIC / "index.html").read_text()


def test_vercel_serves_only_the_static_build():
    config = json.loads((record.ROOT / "vercel.json").read_text())
    assert config["outputDirectory"] == "site"
    assert config["buildCommand"] == "sh scripts/static-site.sh site"
    csp = {h["key"]: h["value"] for h in config["headers"][0]["headers"]}["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "connect-src 'self'" in csp
