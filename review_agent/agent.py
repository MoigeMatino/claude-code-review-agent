"""Run one review: point the agent at a folder, get back checked findings plus what it cost."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    ResultMessage,
    ToolUseBlock,
    query,
)

from .findings import REVIEW_SCHEMA, Finding, InvalidReview, parse_review
from .guard import READ_ONLY_TOOLS, check_tool_call
from .prompt import SYSTEM_PROMPT, task_prompt

# Sonnet by default: the benchmark will say whether the stronger model earns its price.
DEFAULT_MODEL = "claude-sonnet-5-6"
DEFAULT_BUDGET_USD = 0.50
DEFAULT_MAX_TURNS = 40

QueryFn = Callable[..., AsyncIterator[Any]]


@dataclass
class ReviewResult:
    status: str  # ok | over_budget | max_turns | invalid_output | error
    summary: str = ""
    strengths: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    model: str = ""
    cost_usd: float = 0.0
    turns: int = 0
    duration_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    refused_calls: list[str] = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> dict:
        data = self.__dict__.copy()
        data["findings"] = [f.to_dict() for f in self.findings]
        return data


STATUS_BY_SUBTYPE = {
    "error_max_budget_usd": "over_budget",
    "error_max_turns": "max_turns",
    "error_max_structured_output_retries": "invalid_output",
}


def build_options(
    root: Path, model: str, budget_usd: float, max_turns: int, refused: list[str]
) -> ClaudeAgentOptions:
    async def guard(hook_input: Any, _tool_use_id: str | None, _context: Any) -> dict:
        """Runs before every tool call, including ones the permission rules would allow."""
        tool, args = hook_input["tool_name"], hook_input.get("tool_input") or {}
        reason = check_tool_call(root, tool, args)
        if not reason:
            return {}
        refused.append(f"{tool}: {reason}")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }

    return ClaudeAgentOptions(
        cwd=str(root),
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=list(READ_ONLY_TOOLS),  # the only tools that exist for the agent
        allowed_tools=list(READ_ONLY_TOOLS),
        permission_mode="dontAsk",  # anything not approved is refused, never waits on a person
        hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[guard])]},  # checks every call
        setting_sources=[],  # ignore the user's own Claude settings
        max_budget_usd=budget_usd,
        max_turns=max_turns,
        output_format={"type": "json_schema", "schema": REVIEW_SCHEMA},
    )


async def review(
    path: str | Path,
    *,
    model: str = DEFAULT_MODEL,
    budget_usd: float = DEFAULT_BUDGET_USD,
    max_turns: int = DEFAULT_MAX_TURNS,
    focus: str | None = None,
    files: list[str] | None = None,
    on_progress: Callable[[str], None] | None = None,
    query_fn: QueryFn = query,
) -> ReviewResult:
    root = Path(path).resolve()
    if not root.is_dir():
        return ReviewResult(status="error", model=model, error=f"{root} is not a folder")
    refused: list[str] = []
    options = build_options(root, model, budget_usd, max_turns, refused)
    final: ResultMessage | None = None
    try:
        async for message in query_fn(prompt=task_prompt(focus, files), options=options):
            if isinstance(message, AssistantMessage) and on_progress:
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        on_progress(describe_call(block.name, block.input))
            elif isinstance(message, ResultMessage):
                final = message
    except Exception as exc:  # the CLI process failed, the network dropped, no credentials
        return ReviewResult(
            status="error", model=model, refused_calls=refused, error=f"{type(exc).__name__}: {exc}"
        )
    if final is None:
        return ReviewResult(
            status="error",
            model=model,
            refused_calls=refused,
            error="the agent ended without a result",
        )

    usage = final.usage or {}
    result = ReviewResult(
        status=STATUS_BY_SUBTYPE.get(final.subtype, "ok"),
        model=model,
        cost_usd=final.total_cost_usd or 0.0,
        turns=final.num_turns,
        duration_ms=final.duration_ms,
        input_tokens=usage.get("input_tokens", 0),
        output_tokens=usage.get("output_tokens", 0),
        refused_calls=refused,
    )
    if result.status != "ok":
        return result
    if final.is_error:
        result.status = "error"
        result.error = final.stop_reason or "; ".join(final.errors or []) or "unknown error"
        return result
    try:
        parsed = parse_review(final.structured_output)
        result.summary, result.strengths = parsed.summary, parsed.strengths
        result.findings = parsed.findings
    except InvalidReview as exc:
        result.status, result.error = "invalid_output", str(exc)
    return result


def describe_call(tool: str, args: dict) -> str:
    """One line for the progress display, e.g. 'read app/models.py'."""
    if tool == "Read":
        return f"read {args.get('file_path', '?')}"
    if tool == "Glob":
        return f"list {args.get('pattern', '?')}"
    if tool == "Grep":
        return f"search for {args.get('pattern', '?')!r}"
    return tool
