"""The review page's server: starting reviews, streaming progress, refusing what it should."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from review_agent.agent import ReviewResult, review
from review_agent.demo import DEMO_MODEL, SAMPLE_REVIEW, SCRIPT, make_demo_query
from review_agent.findings import parse_review
from review_agent.web import server
from tests.fakes import GOOD_REVIEW

LOCAL = "http://127.0.0.1:8765"


def finished(**kw):
    parsed = parse_review(GOOD_REVIEW)
    return ReviewResult(
        status="ok",
        summary=parsed.summary,
        strengths=parsed.strengths,
        findings=parsed.findings,
        model="claude-sonnet-5-6",
        cost_usd=0.12,
        turns=6,
        duration_ms=8400,
        **kw,
    )


def fake_review(result=None, steps=("read shop/cart.py", "search for 'discount'")):
    calls = []

    async def review_fn(path, *, model, budget_usd, on_progress, **kw):
        calls.append({"path": path, "model": model, "budget_usd": budget_usd, **kw})
        for step in steps:
            on_progress(step)
            await asyncio.sleep(0)
        return result or finished()

    review_fn.calls = calls
    return review_fn


@pytest.fixture
def client_for():
    def make(review_fn=None, **kw):
        app = server.create_app(review_fn or fake_review(), **kw)
        return TestClient(app, base_url=LOCAL)

    return make


def start(client, path, cap=0.5, **headers):
    return client.post("/api/reviews", json={"path": str(path), "cap_usd": cap}, headers=headers)


def events(client, job_id):
    """Read the event stream to the end: a list of (event, data)."""
    out = []
    with client.stream("GET", f"/api/reviews/{job_id}/events") as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        name = None
        for line in response.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                out.append((name, json.loads(line[6:])))
    return out


def test_serves_the_page_and_its_files(client_for):
    client = client_for()
    assert "What are you about to open a pull request for?" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/fonts/ibm-plex-sans-latin-400-normal.woff2").status_code == 200


def test_a_review_streams_each_step_then_the_result(client_for, tmp_path):
    fn = fake_review()
    client = client_for(fn, model="claude-sonnet-5-6")
    job = start(client, tmp_path, cap=0.75).json()
    assert job["status"] == "running"
    stream = events(client, job["id"])
    assert [e for e, _ in stream] == ["progress", "progress", "done"]
    assert stream[0][1]["text"] == "read shop/cart.py"
    result = stream[-1][1]["result"]
    assert result["status"] == "ok"
    assert result["strengths"] == GOOD_REVIEW["strengths"]
    assert result["findings"][0]["impact"].startswith("Customers get the discount twice")
    assert fn.calls[0]["budget_usd"] == 0.75
    assert fn.calls[0]["model"] == "claude-sonnet-5-6"


def test_the_stream_can_be_reread_after_it_ends(client_for, tmp_path):
    client = client_for()
    job = start(client, tmp_path).json()
    first = events(client, job["id"])
    assert events(client, job["id"]) == first


def test_a_stopped_review_is_reported_as_stopped(client_for, tmp_path):
    stopped = ReviewResult(status="over_budget", model="m", cost_usd=0.5)
    client = client_for(fake_review(stopped))
    job = start(client, tmp_path).json()
    done = events(client, job["id"])[-1][1]["result"]
    assert (done["status"], done["findings"]) == ("over_budget", [])
    assert client.get("/api/reviews").json()[0]["status"] == "over_budget"


def test_a_review_that_crashes_still_ends_the_stream(client_for, tmp_path):
    async def broken(path, **kw):
        raise RuntimeError("boom")

    client = client_for(broken)
    job = start(client, tmp_path).json()
    done = events(client, job["id"])[-1][1]["result"]
    assert (done["status"], done["error"]) == ("error", "RuntimeError: boom")


def test_history_lists_newest_first(client_for, tmp_path):
    client = client_for()
    for _ in range(2):
        events(client, start(client, tmp_path).json()["id"])
    ids = [j["id"] for j in client.get("/api/reviews").json()]
    assert ids == [2, 1]


def test_a_missing_folder_is_refused_in_plain_words(client_for, tmp_path):
    fn = fake_review()
    response = start(client_for(fn), tmp_path / "nope")
    assert response.status_code == 400
    assert response.json()["detail"].startswith("There's no folder at")
    assert fn.calls == []


@pytest.mark.parametrize("cap", [0, 0.01, 5.01, 100])
def test_a_cap_outside_the_limits_is_refused(client_for, tmp_path, cap):
    fn = fake_review()
    assert start(client_for(fn), tmp_path, cap=cap).status_code == 400
    assert fn.calls == []


def test_another_site_cannot_start_a_review(client_for, tmp_path):
    fn = fake_review()
    client = client_for(fn)
    assert start(client, tmp_path, origin="https://evil.example").status_code == 403
    assert start(client, tmp_path, origin=LOCAL).status_code == 201
    assert len(fn.calls) == 1


def test_a_plain_form_post_cannot_start_a_review(client_for, tmp_path):
    """Forms can be sent cross-site without a preflight; JSON can't. Only JSON is accepted."""
    fn = fake_review()
    response = client_for(fn).post(
        "/api/reviews",
        content=json.dumps({"path": str(tmp_path)}),
        headers={"content-type": "text/plain"},
    )
    assert response.status_code == 415
    assert fn.calls == []


def test_requests_not_addressed_to_localhost_are_refused(client_for):
    """Blocks DNS rebinding: a site whose name resolves to 127.0.0.1 can't reach the API."""
    client = TestClient(server.create_app(fake_review()), base_url="http://evil.example")
    assert client.get("/api/config").status_code == 400


def test_config_says_whether_it_is_a_demo(client_for):
    assert client_for().get("/api/config").json()["demo"] is False
    demo = client_for(demo=True).get("/api/config").json()
    assert demo["demo"] is True and demo["model"] == DEMO_MODEL
    assert demo["suggested_path"].endswith("codebases/invoicing")


def test_demo_mode_runs_the_real_review_with_a_scripted_claude(client_for, tmp_path):
    fn = fake_review()
    client = client_for(fn, demo=True)
    events(client, start(client, tmp_path).json()["id"])
    assert fn.calls[0]["model"] == DEMO_MODEL
    assert "query_fn" in fn.calls[0]


def test_the_demo_review_goes_through_the_real_checks(tmp_path):
    steps = []
    r = asyncio.run(review(tmp_path, query_fn=make_demo_query(delay=0), on_progress=steps.append))
    assert r.status == "ok" and r.cost_usd == 0
    assert len(steps) == len(SCRIPT) and steps[2] == "read invoicing/store.py"
    assert [f.line for f in r.findings] == [50, 22, 89]
    assert r.strengths == SAMPLE_REVIEW["strengths"]
    assert r.refused_calls == []


def test_the_real_guard_runs_on_every_demo_call(tmp_path, monkeypatch):
    """Turn the guard against the script: every scripted call should then be refused."""
    monkeypatch.setattr("review_agent.agent.check_tool_call", lambda *a: "refused for the test")
    r = asyncio.run(review(tmp_path, query_fn=make_demo_query(delay=0)))
    assert len(r.refused_calls) == len(SCRIPT)


def test_serve_listens_on_this_computer_only():
    seen = {}
    assert (
        server.main(["--demo", "--port", "9000"], run_server=lambda app, **kw: seen.update(kw)) == 0
    )
    assert (seen["host"], seen["port"]) == ("127.0.0.1", 9000)
