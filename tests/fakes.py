"""A stand-in for the Claude Agent SDK's query(): replays scripted messages, records the call."""

from claude_agent_sdk import AssistantMessage, ResultMessage, ToolUseBlock

GOOD_REVIEW = {
    "summary": "One real bug in the discount code.",
    "strengths": ["Prices are kept in whole cents in shop/money.py, so totals never drift."],
    "findings": [
        {
            "title": "Discount applied twice",
            "severity": "high",
            "category": "correctness",
            "file": "shop/cart.py",
            "line": 42,
            "impact": "Customers get the discount twice and pay too little.",
            "explanation": "apply_discount runs in both add() and total().",
            "suggestion": "Apply it once, in total().",
            "confidence": "high",
            "fix_code": "",
            "fix_lines": 0,
        },
        {
            "title": "Unused import",
            "severity": "low",
            "category": "maintainability",
            "file": "shop/cart.py",
            "line": 1,
            "impact": "None for users; the next reader wonders what os is for.",
            "explanation": "os is imported and never used.",
            "suggestion": "Remove it.",
            "confidence": "medium",
            "fix_code": "",
            "fix_lines": 0,
        },
    ],
}


def result(subtype="success", structured=None, is_error=False, cost=0.0123, **extra):
    return ResultMessage(
        subtype=subtype,
        duration_ms=8400,
        duration_api_ms=8000,
        is_error=is_error,
        num_turns=6,
        session_id="s1",
        total_cost_usd=cost,
        usage={"input_tokens": 5100, "output_tokens": 900},
        structured_output=structured,
        **extra,
    )


def tool_call(name, **args):
    return AssistantMessage(content=[ToolUseBlock(id="t", name=name, input=args)], model="m")


class FakeQuery:
    def __init__(self, *messages, raises=None):
        self.messages = messages
        self.raises = raises
        self.calls = []

    async def __call__(self, *, prompt, options):
        self.calls.append((prompt, options))
        for m in self.messages:
            yield m
        if self.raises:
            raise self.raises
