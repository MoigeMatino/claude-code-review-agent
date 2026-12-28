"""review-agent PATH: review a folder and print the findings (or JSON with --json)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .agent import DEFAULT_BUDGET_USD, DEFAULT_MAX_TURNS, DEFAULT_MODEL, ReviewResult, review
from .changes import ChangesError, changes

EXIT_OK, EXIT_FINDINGS, EXIT_FAILED = 0, 1, 2


def format_text(result: ReviewResult) -> str:
    lines = []
    if result.status != "ok":
        lines.append(f"Review did not finish: {result.status}. {result.error}".rstrip())
    else:
        lines.append(result.summary)
        lines.append("")
        if result.strengths:
            lines.append("What's good:")
            lines.extend(f"  + {s}" for s in result.strengths)
            lines.append("")
        if not result.findings:
            lines.append("No findings.")
        for n, f in enumerate(result.findings):
            if n:
                lines.append("")
            lines.append(
                f"[{f.severity}] {f.file}:{f.line}  {f.title}  ({f.category}, "
                f"{f.confidence} confidence)"
            )
            lines.append(f"    What could happen: {f.impact}")
            lines.append(f"    Why: {f.explanation}")
            lines.append(f"    Fix: {f.suggestion}")
            if f.fix_code:
                last = f.line + f.fix_lines - 1
                where = f"line {f.line}" if last == f.line else f"lines {f.line}-{last}"
                lines.append(f"    Try this instead ({where}):")
                lines.extend(f"      | {code}" for code in f.fix_code.splitlines())
    lines.append("")
    lines.append(
        f"{result.model} · {result.turns} turns · ${result.cost_usd:.4f} · "
        f"{result.duration_ms / 1000:.1f}s"
    )
    if result.refused_calls:
        lines.append(
            f"Refused {len(result.refused_calls)} tool call(s): " + "; ".join(result.refused_calls)
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None, review_fn=review) -> int:
    parser = argparse.ArgumentParser(prog="review-agent", description=__doc__)
    parser.add_argument("path", help="folder to review")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--max-cost",
        type=float,
        default=DEFAULT_BUDGET_USD,
        help=f"stop when the estimated cost reaches this, in USD (default {DEFAULT_BUDGET_USD})",
    )
    parser.add_argument("--max-turns", type=int, default=DEFAULT_MAX_TURNS)
    parser.add_argument("--focus", help="what to pay most attention to")
    parser.add_argument(
        "--changes",
        action="store_true",
        help="review only what this branch changes (against main, or --base)",
    )
    parser.add_argument("--base", help="the branch to compare with (default: main, else master)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    progress = None if args.json else (lambda line: print(f"  … {line}", file=sys.stderr))
    files = None
    if args.changes or args.base:
        try:
            branch = changes(Path(args.path), args.base)
        except ChangesError as err:
            print(err, file=sys.stderr)
            return EXIT_FAILED
        if branch is None:
            print("Not a git repository: reviewing the whole folder.", file=sys.stderr)
        elif not branch.files:
            against = f"against {branch.base}" if branch.base else "(no main or master)"
            print(f"No changes {against}: reviewing the whole folder.", file=sys.stderr)
        else:
            files = branch.files
            print(f"{branch.branch} → {branch.base} · {len(files)} files", file=sys.stderr)
    result = asyncio.run(
        review_fn(
            args.path,
            model=args.model,
            budget_usd=args.max_cost,
            max_turns=args.max_turns,
            focus=args.focus,
            files=files,
            on_progress=progress,
        )
    )
    print(json.dumps(result.to_dict(), indent=2) if args.json else format_text(result))
    if result.status != "ok":
        return EXIT_FAILED
    return EXIT_FINDINGS if result.findings else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
