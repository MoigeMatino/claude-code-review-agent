"""The shape of a review: what the agent must return, checked before anyone sees it."""

from __future__ import annotations

from dataclasses import asdict, dataclass

SEVERITIES = ("critical", "high", "medium", "low")
CATEGORIES = ("correctness", "security", "reliability", "performance", "maintainability")
CONFIDENCES = ("high", "medium", "low")
MAX_STRENGTHS = 3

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

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Review:
    summary: str
    strengths: list[str]  # what was done well; never scored
    findings: list[Finding]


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
        findings.append(finding)
    order = {s: n for n, s in enumerate(SEVERITIES)}
    findings.sort(key=lambda f: (order[f.severity], f.file, f.line))
    return Review(summary, strengths, findings)
