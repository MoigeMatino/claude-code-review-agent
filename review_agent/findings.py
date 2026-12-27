"""The shape of a review: what the agent must return, checked before anyone sees it."""

from __future__ import annotations

from dataclasses import asdict, dataclass

SEVERITIES = ("critical", "high", "medium", "low")
CATEGORIES = ("correctness", "security", "reliability", "performance", "maintainability")
CONFIDENCES = ("high", "medium", "low")
MAX_STRENGTHS = 3
MAX_FIX_LINES = 20  # a fix shown as code replaces at most this many lines

# JSON Schema the model's final answer must match (passed to the SDK as output_format).
REVIEW_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "strengths", "findings"],
    "properties": {
        "summary": {"type": "string"},
        "strengths": {"type": "array", "maxItems": MAX_STRENGTHS, "items": {"type": "string"}},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "title",
                    "severity",
                    "category",
                    "file",
                    "line",
                    "impact",
                    "explanation",
                    "suggestion",
                    "confidence",
                    "fix_code",
                    "fix_lines",
                ],
                "properties": {
                    "title": {"type": "string"},
                    "severity": {"type": "string", "enum": list(SEVERITIES)},
                    "category": {"type": "string", "enum": list(CATEGORIES)},
                    "file": {"type": "string"},
                    "line": {"type": "integer"},
                    "impact": {"type": "string"},
                    "explanation": {"type": "string"},
                    "suggestion": {"type": "string"},
                    "confidence": {"type": "string", "enum": list(CONFIDENCES)},
                    # The fix as code, only when it's small and certain: the lines that replace
                    # `fix_lines` lines starting at `line`. Empty code and 0 lines otherwise.
                    "fix_code": {"type": "string"},
                    "fix_lines": {"type": "integer", "minimum": 0, "maximum": MAX_FIX_LINES},
                },
            },
        },
    },
}


class InvalidReview(ValueError):
    """The model's answer didn't match the schema."""


@dataclass(frozen=True)
class Finding:
    title: str
    severity: str
    category: str
    file: str
    line: int
    impact: str  # what could happen to someone using the app
    explanation: str
    suggestion: str
    confidence: str
    fix_code: str = ""  # replaces `fix_lines` lines from `line`; "" when there's no exact fix
    fix_lines: int = 0  # never scored, like the suggestion

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Review:
    summary: str
    strengths: list[str]  # what was done well; never scored
    findings: list[Finding]


def check_fix(i: int, finding: Finding) -> None:
    """A fix as code comes with how many lines it replaces, and neither comes alone."""
    code, count = finding.fix_code, finding.fix_lines
    if not isinstance(code, str):
        raise InvalidReview(f"finding {i}: fix_code must be text")
    if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= MAX_FIX_LINES:
        raise InvalidReview(
            f"finding {i}: fix_lines must be a whole number from 0 to {MAX_FIX_LINES}"
        )
    if bool(code.strip()) != bool(count):
        raise InvalidReview(
            f"finding {i}: fix_code and fix_lines go together: code that replaces 1 to "
            f"{MAX_FIX_LINES} lines, or no code and 0"
        )


def parse_review(data: object) -> Review:
    """Check the model's structured answer field by field; raise InvalidReview if it's wrong.

    The SDK validates against the schema too, but this is the line the rest of the code trusts,
    so it doesn't depend on that.
    """
    if not isinstance(data, dict):
        raise InvalidReview("the answer is not an object")
    summary = data.get("summary")
    raw = data.get("findings")
    if not isinstance(summary, str) or not isinstance(raw, list):
        raise InvalidReview("the answer needs a summary string and a findings list")
    strengths = data.get("strengths")
    if not isinstance(strengths, list) or not all(
        isinstance(s, str) and s.strip() for s in strengths
    ):
        raise InvalidReview("the answer needs a strengths list of non-empty strings")
    if len(strengths) > MAX_STRENGTHS:
        raise InvalidReview(f"the answer lists {len(strengths)} strengths; at most {MAX_STRENGTHS}")
    findings = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise InvalidReview(f"finding {i} is not an object")
        try:
            finding = Finding(**{k: item[k] for k in Finding.__dataclass_fields__})
        except KeyError as missing:
            raise InvalidReview(f"finding {i} has no {missing}") from None
        if finding.severity not in SEVERITIES:
            raise InvalidReview(f"finding {i}: unknown severity {finding.severity!r}")
        if finding.category not in CATEGORIES:
            raise InvalidReview(f"finding {i}: unknown category {finding.category!r}")
        if finding.confidence not in CONFIDENCES:
            raise InvalidReview(f"finding {i}: unknown confidence {finding.confidence!r}")
        if not isinstance(finding.line, int) or isinstance(finding.line, bool) or finding.line < 0:
            raise InvalidReview(f"finding {i}: line must be a whole number")
        check_fix(i, finding)
        findings.append(finding)
    order = {s: n for n, s in enumerate(SEVERITIES)}
    findings.sort(key=lambda f: (order[f.severity], f.file, f.line))
    return Review(summary, strengths, findings)
