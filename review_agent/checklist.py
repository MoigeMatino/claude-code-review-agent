"""A review as a Markdown checklist: to work through, or to paste into a pull request description.

The groups are defined here and nowhere else: the page reads them from the server, so the
checklist always matches what the page shows. A review that didn't finish says so at the top and
lists nothing, because an unfinished review isn't a clean one.
"""

from __future__ import annotations

from pathlib import Path

from .agent import ReviewResult
from .findings import Finding

GROUPS = [
    {
        "key": "fix",
        "title": "Before your pull request",
        "note": "These would hurt someone using your app.",
        "severities": ["critical", "high"],
    },
    {
        "key": "worth",
        "title": "Worth fixing",
        "note": "Not urgent, but they'll bite later.",
        "severities": ["medium"],
    },
    {
        "key": "later",
        "title": "When you have time",
        "note": "Small things.",
        "severities": ["low"],
    },
]

STOPPED = {
    "over_budget": "It stopped at the {cap} cap before finishing.",
    "max_turns": "It ran out of steps before finishing.",
    "invalid_output": "Its answer didn't have the right shape, so it was set aside.",
    "error": "It couldn't run.",
}


def grouped(findings: list[Finding]) -> list[tuple[dict, list[tuple[int, Finding]]]]:
    """Each group with its findings, in the order the page shows them; each keeps its position."""
    return [
        (g, [(i, f) for i, f in enumerate(findings) if f.severity in g["severities"]])
        for g in GROUPS
    ]


def to_markdown(
    result: ReviewResult,
    *,
    folder: str,
    branch: dict | None = None,
    cap_usd: float | None = None,
    answers: dict[int, str] | None = None,
    when: str = "",
) -> str:
    answers = answers or {}
    # Only the folder's name: the full path would put your home folder in a pull request.
    what = f"`{branch['branch']}` → `{branch['base']}`" if branch else f"`{Path(folder).name}`"
    lines = [f"## Review of {what}", ""]
    sign = [result.model or "unknown model", f"{result.duration_ms / 1000:.0f} s"]
    cost = f"${result.cost_usd:.2f}"
    sign.append(f"{cost} of a ${cap_usd:.2f} cap" if cap_usd is not None else cost)
    if when:
        sign.append(when[:10])
    lines += [" · ".join(sign), ""]

    if result.status != "ok":
        cap = f"${cap_usd:.2f}" if cap_usd is not None else "spending"
        why = STOPPED.get(result.status, STOPPED["error"]).format(cap=cap)
        lines += [
            f"**This review didn't finish.** {why} It is not a clean result: nothing here "
            "means nothing is wrong.",
            "",
        ]
        return "\n".join(lines)

    if result.summary:
        lines += [result.summary, ""]
    if not result.findings:
        lines += ["Nothing to fix. Ready for your pull request.", ""]
    not_a_problem = []
    for group, items in grouped(result.findings):
        kept = [(i, f) for i, f in items if answers.get(i) != "nope"]
        not_a_problem += [f for i, f in items if answers.get(i) == "nope"]
        if not kept:
            continue
        lines += [f"### {group['title']}", ""]
        for i, f in kept:
            later = " *(left for later)*" if answers.get(i) == "later" else ""
            lines.append(f"- [ ] **{f.title}** (`{f.file}:{f.line}`){later}")
            lines.append(f"  {f.impact}")
            lines.append(f"  Fix: {f.suggestion}")
            if f.fix_code:
                lines.append("  ```")
                lines += [f"  {code}" for code in f.fix_code.split("\n")]
                lines.append("  ```")
        lines.append("")
    if result.strengths:
        lines += ["### What was done well", ""]
        lines += [f"- {s}" for s in result.strengths]
        lines.append("")
    if not_a_problem:
        lines += ["### Set aside as not a problem", ""]
        lines += [f"- {f.title} (`{f.file}:{f.line}`)" for f in not_a_problem]
        lines.append("")
    return "\n".join(lines)
