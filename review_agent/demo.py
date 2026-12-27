"""Demo mode: a scripted Claude, so the review page can be tried without an API key or cost.

`demo_query` stands in for the SDK's `query`. Everything around it is the real code: `review()`
builds the real options, the real guard hook checks every scripted tool call, and the scripted
answer goes through the real parser. Every demo review returns the same sample: a review of the
invoicing benchmark codebase. The page says so.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from typing import Any

from claude_agent_sdk import AssistantMessage, ResultMessage, ToolUseBlock

DEMO_MODEL = "demo (no Claude, no cost)"

# The calls a reviewer might make, in order. Paths are relative to the folder under review.
SCRIPT: list[tuple[str, dict]] = [
    ("Glob", {"pattern": "**/*.py"}),
    ("Read", {"file_path": "invoicing/models.py"}),
    ("Read", {"file_path": "invoicing/store.py"}),
    ("Grep", {"pattern": "execute("}),
    ("Read", {"file_path": "invoicing/service.py"}),
    ("Read", {"file_path": "tests/test_invoicing.py"}),
]

SAMPLE_REVIEW: dict = {
    "summary": (
        "Well organised, with careful money handling. Two things to fix before the pull request: "
        "the customer search can be tricked into showing every customer, and coupons work the "
        "wrong way round. One more is worth fixing when you can."
    ),
    "strengths": [
        "Money is kept in whole cents (invoicing/models.py), so totals never drift from rounding.",
        "New invoices are checked first (invoicing/service.py): no empty invoices, no unknown "
        "customers, no negative prices.",
    ],
    "findings": [
        {
            "title": "The customer search can be tricked into showing every customer",
            "severity": "critical",
            "category": "security",
            "file": "invoicing/store.py",
            "line": 50,
            "impact": "Anyone who can type in the search box could list every customer's name "
            "and email.",
            "explanation": "The search text is pasted straight into the SQL, so text like "
            "' OR '1'='1 changes what the query asks for.",
            "suggestion": "Let the database fill in the value: WHERE name LIKE ? with "
            '(f"%{name}%",) as the parameters.',
            "confidence": "high",
            "fix_code": (
                '            "SELECT id, name, email FROM customers WHERE name LIKE ? "\n'
                '            "ORDER BY name",\n'
                '            (f"%{name}%",),'
            ),
            "fix_lines": 1,
        },
        {
            "title": "Valid coupons give no discount, and expired ones do",
            "severity": "high",
            "category": "correctness",
            "file": "invoicing/service.py",
            "line": 22,
            "impact": "A customer with a valid coupon pays full price, and an old coupon still "
            "works.",
            "explanation": "The date check is the wrong way round: expires_on < today is only "
            "true once the coupon has expired.",
            "suggestion": "Apply the discount when today <= coupon.expires_on.",
            "confidence": "high",
            "fix_code": "    if today <= coupon.expires_on:",
            "fix_lines": 1,
        },
        {
            "title": "Listing invoices slows down as you grow",
            "severity": "medium",
            "category": "performance",
            "file": "invoicing/store.py",
            "line": 89,
            "impact": "With 10,000 invoices, this page makes 10,001 database queries.",
            "explanation": "Each invoice's customer is fetched with its own query inside the loop.",
            "suggestion": "Fetch invoices and customers together, in one query with a JOIN.",
            "confidence": "medium",
            # No code: the right JOIN depends on more than these lines, so the words stand alone.
            "fix_code": "",
            "fix_lines": 0,
        },
    ],
}


def make_demo_query(delay: float = 0.9):
    """A stand-in for the SDK's `query` that plays SCRIPT, pausing `delay` seconds per step."""

    async def demo_query(*, prompt: str, options: Any) -> AsyncIterator[Any]:
        started = time.monotonic()
        guard = options.hooks["PreToolUse"][0].hooks[0]
        for n, (tool, args) in enumerate(SCRIPT):
            await asyncio.sleep(delay)
            # The real guard runs on every scripted call, as the SDK would run it.
            await guard({"tool_name": tool, "tool_input": args}, f"demo-{n}", None)
            yield AssistantMessage(
                content=[ToolUseBlock(id=f"demo-{n}", name=tool, input=args)], model=DEMO_MODEL
            )
        await asyncio.sleep(delay)
        yield ResultMessage(
            subtype="success",
            duration_ms=int((time.monotonic() - started) * 1000),
            duration_api_ms=0,
            is_error=False,
            num_turns=len(SCRIPT) + 1,
            session_id="demo",
            total_cost_usd=0.0,
            usage={"input_tokens": 0, "output_tokens": 0},
            structured_output=SAMPLE_REVIEW,
        )

    return demo_query
