"""The review page's server: starting reviews, streaming progress, refusing what it should."""

import asyncio
import dataclasses
import json
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

from review_agent.agent import ReviewResult, review
from review_agent.demo import DEMO_MODEL, SAMPLE_REVIEW, SCRIPT, make_demo_query
from review_agent.findings import CATEGORIES, parse_review
from review_agent.freeze import BENCH
from review_agent.lessons import LESSONS, TRUSTED_SITES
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
    # One event loop for the whole test, as in the real server, so background work keeps running
    # between requests. Without `with`, each request gets its own loop.
    opened = []

    def make(review_fn=None, **kw):
        app = server.create_app(review_fn or fake_review(), **kw)
        client = TestClient(app, base_url=LOCAL)
        opened.append(client.__enter__())
        return client

    yield make
    for client in opened:
        client.__exit__(None, None, None)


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


# --- The code around each finding (#17) ---


def cart_file(root, lines=60):
    (root / "shop").mkdir(exist_ok=True)
    path = root / "shop" / "cart.py"
    path.write_text("".join(f"line {n}\n" for n in range(1, lines + 1)))
    return path


def finished_review(client, root, result=None):
    """Start a review of `root` that ends with `result` and wait for it to finish."""
    job = start(client, root).json()
    events(client, job["id"])
    return job["id"]


def code(client, job_id, file="shop/cart.py", line=42, around=None):
    params = {"file": file, "line": line}
    if around is not None:
        params["around"] = around
    return client.get(f"/api/reviews/{job_id}/code", params=params)


def test_the_code_around_a_cited_line_is_read_from_disk(client_for, tmp_path):
    cart_file(tmp_path)
    client = client_for()
    job_id = finished_review(client, tmp_path)
    data = code(client, job_id).json()
    assert (data["start"], data["line"], data["end"], data["total"]) == (39, 42, 45, 60)
    assert data["lines"] == [f"line {n}" for n in range(39, 46)]


def test_more_of_the_file_is_clipped_to_the_file_and_capped(client_for, tmp_path):
    cart_file(tmp_path)
    client = client_for()
    job_id = finished_review(client, tmp_path)
    near_top = code(client, job_id, line=1).json()
    assert (near_top["start"], near_top["end"]) == (1, 4)
    whole = code(client, job_id, around=10_000).json()
    assert (whole["start"], whole["end"]) == (1, 60)
    big = tmp_path / "shop" / "cart.py"
    big.write_text("".join(f"line {n}\n" for n in range(1, 1001)))
    capped = code(client, job_id, line=500, around=10_000).json()
    assert (capped["start"], capped["end"]) == (500 - server.MAX_AROUND, 500 + server.MAX_AROUND)


def test_only_files_the_review_cited_can_be_shown(client_for, tmp_path):
    cart_file(tmp_path)
    (tmp_path / "shop" / "other.py").write_text("x = 1\n")
    client = client_for()
    job_id = finished_review(client, tmp_path)
    for file in ("shop/other.py", "../../etc/passwd", str(tmp_path / "shop" / "other.py")):
        response = code(client, job_id, file=file, line=1)
        assert response.status_code == 404
        assert response.json()["detail"] == "That file isn't part of this review."


def with_cited_file(file):
    result = finished()
    first = dataclasses.replace(result.findings[0], file=file, line=1)
    return dataclasses.replace(result, findings=[first])


@pytest.mark.parametrize("file", ["../outside.py", ".env"])
def test_a_cited_file_still_has_to_pass_the_guard(client_for, tmp_path, file):
    root = tmp_path / "project"
    root.mkdir()
    (tmp_path / "outside.py").write_text("secret = 1\n")
    (root / ".env").write_text("KEY=not-a-real-key\n")
    client = client_for(fake_review(with_cited_file(file)))
    job_id = finished_review(client, root)
    response = code(client, job_id, file=file, line=1)
    assert response.status_code == 403
    assert "not-a-real-key" not in response.text and "secret = 1" not in response.text


def test_a_file_that_changed_or_moved_says_so(client_for, tmp_path):
    path = cart_file(tmp_path)
    client = client_for()
    job_id = finished_review(client, tmp_path)
    path.write_text("short\n")
    assert code(client, job_id).status_code == 409
    path.unlink()
    response = code(client, job_id)
    assert response.status_code == 404
    assert "moved" in response.json()["detail"]


def test_an_unfinished_review_has_no_code_to_show(client_for, tmp_path):
    cart_file(tmp_path)
    client = client_for(fake_review(ReviewResult(status="over_budget", error="cap")))
    job_id = finished_review(client, tmp_path)
    assert code(client, job_id).status_code == 404
    assert code(client_for(), 99).status_code == 404


def test_the_demo_review_shows_the_lines_it_cites(client_for):
    """The sample review's lines, read from the real invoicing codebase, are the ones it names."""
    root = BENCH / "codebases" / "invoicing"
    demo = asyncio.run(review(root, query_fn=make_demo_query(delay=0)))
    client = client_for(fake_review(demo))
    job_id = finished_review(client, root)
    shown = [
        code(client, job_id, f.file, f.line, around=0).json()["lines"][0] for f in demo.findings
    ]
    assert "LIKE '%{name}%'" in shown[0]  # SQL built from the search text
    assert "expires_on < today" in shown[1]  # the coupon check the wrong way round
    assert "get_customer(" in shown[2]  # one query per invoice


# --- The idea behind each finding (#17) ---


def test_every_category_has_a_lesson_with_a_trusted_link():
    assert set(LESSONS) == set(CATEGORIES)
    for lesson in LESSONS.values():
        assert lesson["title"] and lesson["text"] and lesson["link_label"]
        link = urlparse(lesson["link"])
        assert link.scheme == "https"
        assert link.hostname in TRUSTED_SITES


def test_the_page_gets_the_lessons(client_for):
    assert client_for().get("/api/config").json()["lessons"] == LESSONS


# --- Try this instead (#36) ---


def test_span_returns_every_line_a_fix_replaces(client_for, tmp_path):
    cart_file(tmp_path)
    client = client_for()
    job_id = finished_review(client, tmp_path)
    data = client.get(
        f"/api/reviews/{job_id}/code",
        params={"file": "shop/cart.py", "line": 42, "around": 1, "span": 3},
    ).json()
    assert (data["start"], data["line"], data["span"], data["end"]) == (41, 42, 3, 45)


@pytest.mark.parametrize("span, status", [(0, 400), (server.MAX_FIX_LINES + 1, 400), (20, 409)])
def test_a_span_out_of_range_is_refused(client_for, tmp_path, span, status):
    cart_file(tmp_path)  # 60 lines: lines 42 to 61 run past the end
    client = client_for()
    job_id = finished_review(client, tmp_path)
    params = {"file": "shop/cart.py", "line": 42, "span": span}
    assert client.get(f"/api/reviews/{job_id}/code", params=params).status_code == status


def test_the_demo_fixes_replace_real_lines_and_keep_their_indentation():
    root = BENCH / "codebases" / "invoicing"
    demo = asyncio.run(review(root, query_fn=make_demo_query(delay=0)))
    fixes = [f for f in demo.findings if f.fix_code]
    assert [f.line for f in fixes] == [50, 22]  # the N+1 fix stays in words
    for f in fixes:
        before = server.excerpt(root, f.file, f.line, around=0, span=f.fix_lines)["lines"]
        after = f.fix_code.splitlines()
        assert before != after
        indent = len(before[0]) - len(before[0].lstrip())
        assert len(after[0]) - len(after[0].lstrip()) == indent


# --- Review the change, not the folder (#37) ---


def branch_repo(root):
    from tests.test_changes import run, write

    run(root, "init", "-q", "-b", "main")
    write(root, "shop/cart.py")
    write(root, "shop/money.py")
    run(root, "add", ".")
    run(root, "commit", "-q", "-m", "start")
    run(root, "checkout", "-q", "-b", "invoice-coupons")
    write(root, "shop/cart.py", "x = 2\n")
    return root


def inspect(client, path, base=None, **headers):
    return client.post("/api/inspect", json={"path": str(path), "base": base}, headers=headers)


def test_inspect_says_what_the_branch_changes(client_for, tmp_path):
    data = inspect(client_for(), branch_repo(tmp_path)).json()
    assert data["repo"] is True
    assert (data["branch"], data["base"], data["files"], data["count"]) == (
        "invoice-coupons",
        "main",
        ["shop/cart.py"],
        1,
    )


def test_inspect_says_when_a_folder_isnt_a_repository(client_for, tmp_path):
    assert inspect(client_for(), tmp_path).json() == {"repo": False}


def test_inspect_refuses_an_unknown_base_and_a_missing_folder(client_for, tmp_path):
    client = client_for()
    response = inspect(client, branch_repo(tmp_path), base="nope")
    assert (response.status_code, response.json()["detail"]) == (
        400,
        "There's no branch called nope here.",
    )
    assert inspect(client, tmp_path / "missing").status_code == 400


def test_another_site_cannot_inspect_a_folder(client_for, tmp_path):
    response = inspect(client_for(), tmp_path, origin="https://evil.example")
    assert response.status_code == 403


def test_a_review_of_the_changes_gets_only_the_changed_files(client_for, tmp_path):
    fn = fake_review()
    client = client_for(fn)
    root = branch_repo(tmp_path)
    job = client.post("/api/reviews", json={"path": str(root), "cap_usd": 0.5}).json()
    events(client, job["id"])
    assert fn.calls[0]["files"] == ["shop/cart.py"]
    assert job["branch"]["branch"] == "invoice-coupons"


def test_a_review_of_the_whole_folder_gets_no_file_list(client_for, tmp_path):
    fn = fake_review()
    client = client_for(fn)
    root = branch_repo(tmp_path)
    body = {"path": str(root), "cap_usd": 0.5, "scope": "folder"}
    job = client.post("/api/reviews", json=body).json()
    events(client, job["id"])
    assert fn.calls[0]["files"] is None and job["branch"] is None


def test_with_no_changes_the_whole_folder_is_reviewed(client_for, tmp_path):
    fn = fake_review()
    client = client_for(fn)
    job = start(client, tmp_path).json()  # not a repository
    events(client, job["id"])
    assert fn.calls[0]["files"] is None


# --- Saved answers (#18) ---


def saved_client(client_for, tmp_path, **kw):
    from review_agent.store import Store

    store = Store(tmp_path / "r.db")
    return client_for(store=store, **kw), store


def finished_job(client, tmp_path):
    job = start(client, tmp_path).json()
    done = [data for name, data in events(client, job["id"]) if name == "done"][0]
    return job, done


def put_answer(client, job_id, position, answer, **headers):
    return client.put(
        f"/api/reviews/{job_id}/answers/{position}", json={"answer": answer}, headers=headers
    )


def test_a_finished_review_is_saved_and_says_so(client_for, tmp_path):
    client, store = saved_client(client_for, tmp_path)
    _, done = finished_job(client, tmp_path)
    assert done["saved"] is True
    import sqlite3

    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT folder, status FROM reviews").fetchall() == [
            (str(tmp_path.resolve()), "ok")
        ]


def test_answers_from_the_page_are_saved(client_for, tmp_path):
    client, store = saved_client(client_for, tmp_path)
    job, _ = finished_job(client, tmp_path)
    assert put_answer(client, job["id"], 1, "nope").json() == {"saved": True}
    assert put_answer(client, job["id"], 0, "later").status_code == 200
    assert put_answer(client, job["id"], 0, "got").status_code == 200
    assert store.answers(1) == {0: "got", 1: "nope"}


def test_a_bad_answer_or_a_missing_note_is_refused(client_for, tmp_path):
    client, _ = saved_client(client_for, tmp_path)
    job, _ = finished_job(client, tmp_path)
    assert put_answer(client, job["id"], 0, "fixed").status_code == 422
    assert put_answer(client, job["id"], 9, "got").status_code == 404
    assert put_answer(client, 99, 0, "got").status_code == 404


def test_another_site_cannot_answer_for_you(client_for, tmp_path):
    client, store = saved_client(client_for, tmp_path)
    job, _ = finished_job(client, tmp_path)
    response = put_answer(client, job["id"], 0, "nope", origin="https://evil.example")
    assert response.status_code == 403
    assert store.answers(1) == {}


def test_without_a_store_nothing_is_saved_and_answers_are_refused(client_for, tmp_path):
    client = client_for()
    job, done = finished_job(client, tmp_path)
    assert done["saved"] is False
    assert put_answer(client, job["id"], 0, "got").status_code == 404


def test_the_server_saves_demo_reviews_apart_and_can_save_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    run = lambda app, **kw: None  # noqa: E731
    assert server.main(["--demo"], run_server=run) == 0
    assert (tmp_path / "review-agent" / "demo.db").is_file()
    assert "make demo-db" in capsys.readouterr().out
    assert server.main(["--no-save"], run_server=run) == 0
    assert not (tmp_path / "review-agent" / "reviews.db").exists()
    assert "Saving nothing" in capsys.readouterr().out


# --- What you're getting better at (#32) ---


def test_progress_is_quiet_without_saved_reviews(client_for):
    assert client_for().get("/api/progress").json() == {"enough": False, "reviews": 0, "needed": 5}


def test_progress_comes_from_the_saved_reviews(client_for, tmp_path):
    from review_agent import sample_history
    from review_agent.store import Store

    store = Store(tmp_path / "demo.db")
    sample_history.write(store)
    data = client_for(store=store).get("/api/progress").json()
    assert (data["enough"], data["reviews"], data["recent"]) == (True, 7, 3)
    assert data["better"] == [{"category": "security", "earlier": 3, "earlier_of": 4}]
    assert data["again"] == [{"category": "correctness", "recent": 2, "recent_of": 3}]


def test_progress_has_its_own_page(client_for):
    client = client_for()
    response = client.get("/progress")
    assert response.status_code == 200
    assert 'id="progress-title"' in response.text
    assert response.text == client.get("/").text  # one page, opened at a different view


# --- History, reopening and the checklist (#19) ---


def test_the_page_gets_its_groups_from_the_server(client_for):
    from review_agent.checklist import GROUPS

    assert client_for().get("/api/config").json()["groups"] == GROUPS


def test_saved_reviews_are_listed_with_their_cap(client_for, tmp_path):
    client, _ = saved_client(client_for, tmp_path)
    finished_job(client, tmp_path)
    [item] = client.get("/api/history").json()
    assert (item["saved_id"], item["status"], item["findings"], item["cap_usd"]) == (
        1,
        "ok",
        2,
        0.5,
    )


def test_a_stopped_review_is_listed_as_stopped(client_for, tmp_path):
    from review_agent.agent import ReviewResult

    client, _ = saved_client(
        client_for,
        tmp_path,
        review_fn=fake_review(ReviewResult(status="over_budget", cost_usd=0.5)),
    )
    finished_job(client, tmp_path)
    [item] = client.get("/api/history").json()
    assert (item["status"], item["cap_usd"]) == ("over_budget", 0.5)


def test_a_saved_review_opens_again_with_your_answers(client_for, tmp_path):
    client, _ = saved_client(client_for, tmp_path)
    job, done = finished_job(client, tmp_path)
    put_answer(client, job["id"], 1, "later")
    opened = client.post("/api/history/1/open", json={}).json()
    assert opened["result"]["findings"] == done["result"]["findings"]
    assert opened["answers"] == {"1": "later"}
    assert opened["job"]["saved_id"] == 1 and opened["job"]["id"] != job["id"]
    # its code view works, like a fresh review's
    (tmp_path / "shop").mkdir()
    (tmp_path / "shop" / "cart.py").write_text("a = 1\nb = 2\n")
    code = client.get(
        f"/api/reviews/{opened['job']['id']}/code", params={"file": "shop/cart.py", "line": 1}
    )
    assert code.status_code == 200 and code.json()["lines"][0] == "a = 1"


def test_reopening_is_refused_for_a_missing_review_or_another_site(client_for, tmp_path):
    client, _ = saved_client(client_for, tmp_path)
    assert client.post("/api/history/9/open", json={}).status_code == 404
    finished_job(client, tmp_path)
    assert (
        client.post(
            "/api/history/1/open", json={}, headers={"origin": "https://evil.example"}
        ).status_code
        == 403
    )


def test_the_checklist_matches_the_saved_answers(client_for, tmp_path):
    client, _ = saved_client(client_for, tmp_path)
    job, _ = finished_job(client, tmp_path)
    put_answer(client, job["id"], 0, "nope")
    response = client.get(f"/api/reviews/{job['id']}/checklist")
    assert response.headers["content-type"].startswith("text/markdown")
    assert "### Set aside as not a problem" in response.text
    assert client.get("/api/reviews/99/checklist").status_code == 404


def test_without_saving_the_history_is_this_sessions(client_for, tmp_path):
    client = client_for()
    finished_job(client, tmp_path)
    [item] = client.get("/api/history").json()
    assert item["saved_id"] is None and item["status"] == "ok"


# --- How far to trust me (#21) ---


def test_trust_has_its_own_page_and_says_not_measured_yet(client_for, tmp_path):
    client = client_for(reports=tmp_path)
    assert client.get("/trust").status_code == 200
    data = client.get("/api/trust").json()
    assert data["measured"] is False and data["benchmark"]["bugs"] == 15


def test_trust_reads_the_reports_it_is_given(client_for):
    from pathlib import Path

    client = client_for(reports=Path(__file__).parent / "fixtures" / "reports")
    [model] = client.get("/api/trust").json()["models"]
    assert model["model"] == "sample (made up)"
    assert model["latest"]["caught"] == [12, 12, 13]


def test_the_page_is_called_second_look(client_for):
    page = client_for().get("/").text
    assert "<title>Second look</title>" in page
    assert "second <b>look</b>" in page
    # The advice about people doesn't borrow the product's name.
    assert "a second look from a person" not in page


# --- Keyboard (#22) ---


def test_the_walk_through_keys_match_what_the_buttons_announce():
    import re

    page = (server.STATIC / "index.html").read_text()
    script = (server.STATIC / "app.js").read_text()
    announced = dict(
        (m.group(2).lower(), m.group(1))
        for m in re.finditer(r'id="(\w+)"[^>]*aria-keyshortcuts="(\w+)"', page)
    )
    keys = dict(
        re.findall(r"(\w+): \"(\w+)\"", re.search(r"const KEYS = \{(.*?)\}", script).group(1))
    )
    assert announced == keys == {"g": "next", "l": "later", "n": "nope", "escape": "back"}
    # The visible hints are for sighted keyboard users; screen readers get aria-keyshortcuts.
    assert page.count("<kbd") == page.count('<kbd aria-hidden="true">') == 4
