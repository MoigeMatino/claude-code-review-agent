"""Run the benchmark: review every codebase N times, score each review, write a report (#8).

    uv run review-agent-bench                # prints the plan and the most it could cost
    uv run review-agent-bench --yes          # runs it: costs money, needs credentials

Every review of every codebase counts, the clean one included. A review that doesn't finish
(budget, turns, refusal, crash) is reported as such, never scored as "found nothing".
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from .agent import DEFAULT_BUDGET_USD, DEFAULT_MODEL, ReviewResult, review
from .freeze import BENCH, current
from .scoring import AnswerKey, CodebaseScore, load_key, score, totals

REPORTS = BENCH.parent / "reports"
ReviewFn = Callable[..., Awaitable[ReviewResult]]


@dataclass
class ReviewRecord:
    run: int
    codebase: str
    result: ReviewResult
    score: CodebaseScore | None = None  # None when the review didn't finish
    skipped: str = ""  # why it wasn't run (the total cap)


@dataclass
class BenchReport:
    model: str
    runs: int
    started: str
    commit: str
    fingerprints: dict
    cap_per_review: float
    cap_total: float
    records: list[ReviewRecord] = field(default_factory=list)

    @property
    def cost(self) -> float:
        return sum(r.result.cost_usd for r in self.records)


def frozen_ok(bench: Path = BENCH) -> bool:
    frozen = json.loads((bench / "frozen.json").read_text())
    return all(frozen[k] == v for k, v in current(bench).items())


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=BENCH.parent,
            check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


async def run_benchmark(
    key: AnswerKey,
    *,
    runs: int = 3,
    model: str = DEFAULT_MODEL,
    cap_per_review: float = DEFAULT_BUDGET_USD,
    cap_total: float = 5.0,
    codebases_dir: Path = BENCH / "codebases",
    review_fn: ReviewFn = review,
    on_progress: Callable[[str], None] = lambda line: None,
) -> BenchReport:
    report = BenchReport(
        model,
        runs,
        datetime.now(UTC).isoformat(timespec="seconds"),
        git_commit(),
        current(),
        cap_per_review,
        cap_total,
    )
    names = sorted(p.name for p in codebases_dir.iterdir() if p.is_dir())
    for run in range(1, runs + 1):
        for name in names:
            left = cap_total - report.cost
            if left <= 0.01:
                report.records.append(
                    ReviewRecord(
                        run,
                        name,
                        ReviewResult(status="skipped", model=model),
                        skipped="total spending cap reached",
                    )
                )
                continue
            on_progress(f"run {run}/{runs}: {name}")
            result = await review_fn(
                codebases_dir / name, model=model, budget_usd=min(cap_per_review, left)
            )
            record = ReviewRecord(run, name, result)
            if result.status == "ok":
                record.score = score(name, result.findings, key)
            report.records.append(record)
    return report


# ---- the report ----------------------------------------------------------------------------


def _finding(f) -> dict:
    return f.to_dict()


def to_json(report: BenchReport, key: AnswerKey) -> dict:
    reviews = []
    for r in report.records:
        entry = {
            "run": r.run,
            "codebase": r.codebase,
            "status": r.result.status,
            "skipped": r.skipped,
            "error": r.result.error,
            "cost_usd": r.result.cost_usd,
            "turns": r.result.turns,
            "duration_ms": r.result.duration_ms,
            "input_tokens": r.result.input_tokens,
            "output_tokens": r.result.output_tokens,
            "refused_calls": r.result.refused_calls,
            "strengths": r.result.strengths,  # recorded, never scored
        }
        if r.score:
            entry |= {
                "caught": [
                    {
                        "bug": m.bug.id,
                        "category_agrees": m.category_agrees,
                        "finding": _finding(m.finding),
                    }
                    for m in r.score.caught
                ],
                "missed": [b.id for b in r.score.missed],
                "duplicates": [_finding(f) for f in r.score.duplicates],
                "unmatched": [_finding(f) for f in r.score.unmatched],
                "false_alarms": [_finding(f) for f in r.score.false_alarms],
            }
        reviews.append(entry)
    return {
        "model": report.model,
        "runs": report.runs,
        "started": report.started,
        "commit": report.commit,
        "fingerprints": report.fingerprints,
        "cap_per_review_usd": report.cap_per_review,
        "cap_total_usd": report.cap_total,
        "cost_usd": round(report.cost, 4),
        "per_run": per_run(report, key),
        "per_bug": per_bug(report, key),
        "reviews": reviews,
    }


def per_run(report: BenchReport, key: AnswerKey) -> list[dict]:
    rows = []
    for run in range(1, report.runs + 1):
        records = [r for r in report.records if r.run == run]
        scores = [r.score for r in records if r.score]
        t = totals(scores, key)
        rows.append(
            {
                "run": run,
                "caught": t.caught,
                "planted": len(key.bugs),
                "labelled_right": t.labelled_right,
                "duplicates": t.duplicates,
                "unmatched": t.unmatched,
                "false_alarms": t.false_alarms,
                "unfinished": sum(1 for r in records if r.score is None),
                "cost_usd": round(sum(r.result.cost_usd for r in records), 4),
                "seconds": round(sum(r.result.duration_ms for r in records) / 1000, 1),
            }
        )
    return rows


def per_bug(report: BenchReport, key: AnswerKey) -> list[dict]:
    caught = {b.id: 0 for b in key.bugs}
    for r in report.records:
        for m in r.score.caught if r.score else []:
            caught[m.bug.id] += 1
    return [
        {
            "bug": b.id,
            "codebase": b.codebase,
            "category": b.category,
            "title": b.title,
            "caught_in_runs": caught[b.id],
        }
        for b in key.bugs
    ]


def to_markdown(data: dict) -> str:
    runs = data["per_run"]
    lines = [
        f"# Benchmark: {data['model']}, {data['runs']} run(s)",
        "",
        f"Started {data['started']} · commit `{data['commit']}` · total cost "
        f"${data['cost_usd']:.4f} (caps: ${data['cap_per_review_usd']:.2f} per review, "
        f"${data['cap_total_usd']:.2f} in all)",
        "",
        "Scoring rules: docs/scoring.md. Unmatched findings are not false alarms until triaged.",
        "",
        "| Run | Caught | Labelled right | False alarms (clean) | Unmatched | Duplicates "
        "| Unfinished | Cost | Time |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in runs:
        lines.append(
            f"| {r['run']} | {r['caught']} / {r['planted']} | {r['labelled_right']} | "
            f"{r['false_alarms']} | {r['unmatched']} | {r['duplicates']} | "
            f"{r['unfinished']} | ${r['cost_usd']:.4f} | {r['seconds']}s |"
        )
    lines += [
        "",
        "## Each planted bug",
        "",
        "| Bug | Codebase | Category | Caught in |",
        "| --- | --- | --- | --- |",
    ]
    for b in data["per_bug"]:
        lines.append(
            f"| {b['title']} | {b['codebase']} | {b['category']} | "
            f"{b['caught_in_runs']} of {data['runs']} |"
        )
    unfinished = [r for r in data["reviews"] if r["status"] != "ok"]
    if unfinished:
        lines += ["", "## Reviews that didn't finish", ""]
        lines += [
            f"- run {r['run']}, {r['codebase']}: {r['status']}"
            f"{' (' + (r['skipped'] or r['error']) + ')' if r['skipped'] or r['error'] else ''}"
            for r in unfinished
        ]
    to_triage = [(r, f) for r in data["reviews"] for f in r.get("unmatched", [])]
    if to_triage:
        lines += ["", "## Unmatched findings, for triage", ""]
        lines += [
            f"- run {r['run']}, {r['codebase']} `{f['file']}:{f['line']}` "
            f"[{f['severity']}, {f['category']}] {f['title']}"
            for r, f in to_triage
        ]
    return "\n".join(lines) + "\n"


def write_report(data: dict, out_dir: Path = REPORTS) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = data["started"][:19].replace(":", "")
    base = out_dir / f"bench-{stamp}-{data['model']}"
    base.with_suffix(".json").write_text(json.dumps(data, indent=2) + "\n")
    base.with_suffix(".md").write_text(to_markdown(data))
    return base.with_suffix(".md")


# ---- command line --------------------------------------------------------------------------


def main(
    argv: list[str] | None = None, review_fn: ReviewFn = review, out_dir: Path = REPORTS
) -> int:
    parser = argparse.ArgumentParser(
        prog="review-agent-bench",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--max-cost", type=float, default=DEFAULT_BUDGET_USD, help="cap per review, USD"
    )
    parser.add_argument(
        "--max-cost-total", type=float, default=5.0, help="cap for the whole run, USD"
    )
    parser.add_argument("--yes", action="store_true", help="really run it (costs money)")
    args = parser.parse_args(argv)

    if not frozen_ok():
        print(
            "The benchmark has changed since it was frozen (bench/frozen.json). A score on it "
            "would mean nothing: see CLAUDE.md.",
            file=sys.stderr,
        )
        return 2
    key = load_key(BENCH / "answer_key.json")
    reviews = args.runs * len([p for p in (BENCH / "codebases").iterdir() if p.is_dir()])
    most = min(reviews * args.max_cost, args.max_cost_total)
    print(
        f"{reviews} reviews ({args.runs} run(s) of each codebase) on {args.model}; "
        f"at most ${most:.2f} (${args.max_cost:.2f} per review, "
        f"${args.max_cost_total:.2f} in all)."
    )
    if not args.yes:
        print("Nothing run. Add --yes to run it.")
        return 0
    report = asyncio.run(
        run_benchmark(
            key,
            runs=args.runs,
            model=args.model,
            cap_per_review=args.max_cost,
            cap_total=args.max_cost_total,
            review_fn=review_fn,
            on_progress=lambda s: print(f"  … {s}", file=sys.stderr),
        )
    )
    data = to_json(report, key)
    path = write_report(data, out_dir)
    for r in data["per_run"]:
        print(
            f"run {r['run']}: caught {r['caught']}/{r['planted']}, "
            f"false alarms {r['false_alarms']}, unmatched {r['unmatched']}, "
            f"${r['cost_usd']:.4f}"
        )
    print(f"Report: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
