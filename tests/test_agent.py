import asyncio

from review_agent.agent import review
from tests.fakes import GOOD_REVIEW, FakeQuery, result, tool_call


def run(path, fake, **kw):
    return asyncio.run(review(path, query_fn=fake, **kw))


def test_a_good_review_comes_back_checked_with_its_cost(tmp_path):
    fake = FakeQuery(tool_call("Read", file_path="shop/cart.py"), result(structured=GOOD_REVIEW))
    r = run(tmp_path, fake)
    assert r.status == "ok"
    assert [f.line for f in r.findings] == [42, 1]
    assert r.strengths == GOOD_REVIEW["strengths"]
    assert r.findings[0].impact.startswith("Customers get the discount twice")
    assert (r.cost_usd, r.turns, r.input_tokens, r.output_tokens) == (0.0123, 6, 5100, 900)


def test_the_agent_gets_read_only_tools_a_cap_and_no_personal_settings(tmp_path):
    fake = FakeQuery(result(structured=GOOD_REVIEW))
    run(tmp_path, fake, budget_usd=0.25, max_turns=12, model="claude-opus-5-6")
    prompt, options = fake.calls[0]
    assert options.tools == ["Read", "Glob", "Grep"]
    assert options.allowed_tools == ["Read", "Glob", "Grep"]
    assert options.permission_mode == "dontAsk"
    [matcher] = options.hooks["PreToolUse"]
    assert matcher.matcher is None  # every tool, not just some
    assert options.setting_sources == []
    assert (options.max_budget_usd, options.max_turns) == (0.25, 12)
    assert options.model == "claude-opus-5-6"
    assert options.cwd == str(tmp_path.resolve())
    assert options.output_format["type"] == "json_schema"


def test_the_guard_runs_before_every_tool_call(tmp_path):
    (tmp_path / ".env").write_text("SECRET=1")
    fake = FakeQuery(result(structured=GOOD_REVIEW))
    r = run(tmp_path, fake)
    guard = fake.calls[0][1].hooks["PreToolUse"][0].hooks[0]

    def decide(tool, **args):
        out = asyncio.run(guard({"tool_name": tool, "tool_input": args}, "t1", None))
        return out.get("hookSpecificOutput", {}).get("permissionDecision", "no objection")

    assert decide("Read", file_path="app.py") == "no objection"
    assert decide("Read", file_path=".env") == "deny"
    assert decide("Read", file_path="/etc/passwd") == "deny"
    assert decide("Bash", command="rm -rf /") == "deny"
    assert len(r.refused_calls) == 3


def test_progress_reports_each_tool_call(tmp_path):
    lines = []
    fake = FakeQuery(
        tool_call("Glob", pattern="**/*.py"),
        tool_call("Read", file_path="shop/cart.py"),
        tool_call("Grep", pattern="discount"),
        result(structured=GOOD_REVIEW),
    )
    run(tmp_path, fake, on_progress=lines.append)
    assert lines == ["list **/*.py", "read shop/cart.py", "search for 'discount'"]


def test_focus_goes_into_the_task(tmp_path):
    fake = FakeQuery(result(structured=GOOD_REVIEW))
    run(tmp_path, fake, focus="security")
    assert fake.calls[0][0].endswith("Focus: security")


def test_stopping_at_the_cost_cap_is_reported_not_hidden(tmp_path):
    r = run(tmp_path, FakeQuery(result(subtype="error_max_budget_usd", is_error=True, cost=0.51)))
    assert (r.status, r.cost_usd, r.findings) == ("over_budget", 0.51, [])


def test_running_out_of_turns_is_reported(tmp_path):
    r = run(tmp_path, FakeQuery(result(subtype="error_max_turns", is_error=True)))
    assert r.status == "max_turns"


def test_an_answer_that_breaks_the_schema_is_rejected(tmp_path):
    r = run(tmp_path, FakeQuery(result(structured={"summary": "x", "findings": [{"title": 1}]})))
    assert r.status == "invalid_output"
    assert r.findings == []


def test_an_answer_in_the_old_shape_is_refused_clearly(tmp_path):
    """Before #31 reviews had no strengths and no impact: such an answer must not pass."""
    old = {k: v for k, v in GOOD_REVIEW.items() if k != "strengths"}
    r = run(tmp_path, FakeQuery(result(structured=old)))
    assert (r.status, r.error) == (
        "invalid_output",
        "the answer needs a strengths list of non-empty strings",
    )


def test_a_refusal_is_an_error_not_an_empty_review(tmp_path):
    r = run(tmp_path, FakeQuery(result(is_error=True, stop_reason="refusal")))
    assert (r.status, r.error) == ("error", "refusal")


def test_a_crash_is_reported(tmp_path):
    r = run(tmp_path, FakeQuery(raises=RuntimeError("CLI exited 1")))
    assert r.status == "error" and "CLI exited 1" in r.error


def test_no_result_message_is_an_error(tmp_path):
    r = run(tmp_path, FakeQuery(tool_call("Read", file_path="a.py")))
    assert r.status == "error"


def test_a_path_that_is_not_a_folder_never_reaches_claude(tmp_path):
    fake = FakeQuery()
    r = run(tmp_path / "missing", fake)
    assert r.status == "error" and fake.calls == []


def test_changed_files_reach_the_prompt(tmp_path):
    fake = FakeQuery(result(structured=GOOD_REVIEW))
    run(tmp_path, fake, files=["shop/cart.py"])
    prompt, _ = fake.calls[0]
    assert "- shop/cart.py" in prompt and "Review the changes on this branch" in prompt
