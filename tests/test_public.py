"""The hosted demo (#50): the sample only, no git, nothing saved, a few reviews at a time."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from review_agent import sample_history
from review_agent.store import Store
from review_agent.web import server
from tests.test_web import events, fake_review, finished

HOST = "second-look.example.com"
PUBLIC = f"https://{HOST}"


@pytest.fixture
def public_app(tmp_path):
    opened = []

    def make(review_fn=None, store=None, **kw):
        app = server.create_app(
            review_fn or fake_review(), public=True, public_hosts=[HOST], store=store, **kw
        )
        client = TestClient(app, base_url=PUBLIC)
        opened.append(client.__enter__())
        return client

    yield make
    for client in opened:
        client.__exit__(None, None, None)


def start(client, path="/etc", scope="changes"):
    body = {"path": path, "cap_usd": 0.5, "scope": scope}
    return client.post("/api/reviews", json=body, headers={"origin": PUBLIC})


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
    response = public_app().post("/api/inspect", json={"path": "/"}, headers={"origin": PUBLIC})
    assert response.json() == {"repo": False}


def test_nothing_a_visitor_does_is_saved(public_app, tmp_path):
    store = Store(tmp_path / "demo.db")
    sample_history.write(store)
    before = store.recent(limit=100)
    client = public_app(store=store)
    job = start(client).json()
    events(client, job["id"])
    assert client.put(
        f"/api/reviews/{job['id']}/answers/0", json={"answer": "got"}, headers={"origin": PUBLIC}
    ).json() == {"saved": False}
    # A reopened sample review takes answers on screen, but they aren't written either.
    saved_id = before[0]["id"]
    opened = client.post(
        f"/api/history/{saved_id}/open", json={}, headers={"origin": PUBLIC}
    ).json()
    client.put(
        f"/api/reviews/{opened['job']['id']}/answers/0",
        json={"answer": "nope"},
        headers={"origin": PUBLIC},
    )
    assert store.recent(limit=100) == before
    assert store.answers(saved_id) == Store(tmp_path / "demo.db").answers(saved_id)


def test_only_a_few_reviews_run_at_once(public_app, monkeypatch):
    monkeypatch.setattr(server, "MAX_RUNNING", 2)
    gate = asyncio.Event()

    async def slow(path, **kw):
        await gate.wait()
        return finished()

    client = public_app(slow)
    assert start(client).status_code == 201
    assert start(client).status_code == 201
    busy = start(client)
    assert busy.status_code == 503
    assert "Try again in a minute" in busy.json()["detail"]


def test_old_finished_reviews_are_forgotten(monkeypatch):
    monkeypatch.setattr(server, "MAX_JOBS", 3)
    done = lambda: type("J", (), {"result": finished()})()  # noqa: E731
    running = type("J", (), {"result": None})()
    jobs = {1: running, 2: done(), 3: done(), 4: done()}
    server.forget_old(jobs)
    # Room is made for the review about to start: the running one stays, the oldest finished go.
    assert sorted(jobs) == [1, 4]


def test_its_own_host_name_works_behind_https_and_others_are_refused(public_app):
    client = public_app()
    assert client.get("/health").json() == {"ok": True}
    # Render's proxy speaks https to the browser and http to the server; same host is fine.
    assert start(client).status_code == 201
    other = client.post(
        "/api/reviews",
        json={"path": "/", "cap_usd": 0.5},
        headers={"origin": "https://evil.example"},
    )
    assert other.status_code == 403
    stranger = TestClient(server.create_app(fake_review(), public=True, public_hosts=[HOST]))
    assert stranger.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_serve_public_listens_on_renders_port_with_the_sample_history(monkeypatch):
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", HOST)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    seen = {}

    def run_server(app, **kw):
        seen.update(kw, app=app)

    assert server.main(["--public"], run_server=run_server) == 0
    assert seen["host"] == "0.0.0.0" and seen["port"] == 10000
    assert seen["proxy_headers"] is False
    client = TestClient(seen["app"], base_url=PUBLIC)
    assert client.get("/api/progress").json()["reviews"] >= 5  # the made-up history
    assert all(r["path"] == sample_history.SAMPLE_FOLDER for r in client.get("/api/history").json())
