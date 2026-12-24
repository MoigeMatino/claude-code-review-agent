"""Score a review against the planted bugs. The rules are fixed before any live run (issue #7).

A finding catches a planted bug when:
  1. it names the same file (relative to the codebase folder), and
  2. its line is inside the bug's line range, give or take LINE_TOLERANCE lines.

Category is not required to match: a crash on an empty log is fairly called reliability or
correctness, and the benchmark measures finding bugs, not labelling them. Whether the category
agrees is reported separately.

Each finding catches at most one bug and each bug is caught at most once. When a finding could
match several bugs (neighbouring lines), pairs are assigned in this order: category agrees first,
then the smallest distance from the bug's range, then the order in the key.

Findings that match no bug: in the clean codebase, false alarms. Elsewhere, "unmatched": they go
to a person for triage (a real extra issue, or a false alarm), never counted automatically.
A second finding on an already-caught bug is a duplicate: neither a catch nor a false alarm.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from .findings import Finding

LINE_TOLERANCE = 3


@dataclass(frozen=True)
class PlantedBug:
    id: str
    codebase: str
    file: str
    lines: tuple[int, int]
    category: str
    severity: str
    title: str


@dataclass(frozen=True)
class AnswerKey:
    bugs: tuple[PlantedBug, ...]
    clean: tuple[str, ...]

    def for_codebase(self, codebase: str) -> list[PlantedBug]:
        return [b for b in self.bugs if b.codebase == codebase]


def load_key(path: str | Path) -> AnswerKey:
    data = json.loads(Path(path).read_text())
    bugs = tuple(
        PlantedBug(
            b["id"],
            b["codebase"],
            b["file"],
            tuple(b["lines"]),
            b["category"],
            b["severity"],
            b["title"],
        )
        for b in data["bugs"]
    )
    return AnswerKey(bugs, tuple(data["clean"]))


@dataclass(frozen=True)
class Match:
    bug: PlantedBug
    finding: Finding
    category_agrees: bool


@dataclass
class CodebaseScore:
    codebase: str
    caught: list[Match] = field(default_factory=list)
    missed: list[PlantedBug] = field(default_factory=list)
    duplicates: list[Finding] = field(default_factory=list)
    unmatched: list[Finding] = field(default_factory=list)  # for triage
    false_alarms: list[Finding] = field(default_factory=list)  # clean codebase only


def normalise_path(path: str, codebase: str) -> str:
    """'./store.py', '/abs/.../codebases/invoicing/invoicing/store.py' -> 'invoicing/store.py'."""
    parts = PurePosixPath(path.replace("\\", "/")).parts
    marker = ("codebases", codebase)
    for i in range(len(parts) - 1):
        if parts[i : i + 2] == marker:
            parts = parts[i + 2 :]
            break
    parts = tuple(p for p in parts if p not in (".", "/"))
    return "/".join(parts)


def distance(bug: PlantedBug, line: int) -> int:
    start, end = bug.lines
    return 0 if start <= line <= end else min(abs(line - start), abs(line - end))


def score(codebase: str, findings: list[Finding], key: AnswerKey) -> CodebaseScore:
    result = CodebaseScore(codebase)
    if codebase in key.clean:
        result.false_alarms = list(findings)
        return result

    bugs = key.for_codebase(codebase)
    order = {b.id: n for n, b in enumerate(bugs)}
    candidates = []
    for fi, f in enumerate(findings):
        file = normalise_path(f.file, codebase)
        for bug in bugs:
            d = distance(bug, f.line)
            if file == bug.file and d <= LINE_TOLERANCE:
                agrees = f.category == bug.category
                candidates.append(((not agrees, d, order[bug.id], fi), fi, bug, agrees))

    used_findings: set[int] = set()
    caught_ids: set[str] = set()
    near_caught: set[int] = set()  # findings that pointed at a bug already taken
    for _, fi, bug, agrees in sorted(candidates, key=lambda c: c[0]):
        if fi in used_findings:
            continue
        if bug.id in caught_ids:
            near_caught.add(fi)
            continue
        used_findings.add(fi)
        caught_ids.add(bug.id)
        result.caught.append(Match(bug, findings[fi], agrees))

    for fi, f in enumerate(findings):
        if fi in used_findings:
            continue
        (result.duplicates if fi in near_caught else result.unmatched).append(f)
    result.missed = [b for b in bugs if b.id not in caught_ids]
    result.caught.sort(key=lambda m: order[m.bug.id])
    return result


@dataclass(frozen=True)
class Totals:
    planted: int
    caught: int
    labelled_right: int
    duplicates: int
    unmatched: int
    false_alarms: int


def totals(scores: list[CodebaseScore], key: AnswerKey) -> Totals:
    scored = {s.codebase for s in scores}
    return Totals(
        planted=sum(1 for b in key.bugs if b.codebase in scored),
        caught=sum(len(s.caught) for s in scores),
        labelled_right=sum(m.category_agrees for s in scores for m in s.caught),
        duplicates=sum(len(s.duplicates) for s in scores),
        unmatched=sum(len(s.unmatched) for s in scores),
        false_alarms=sum(len(s.false_alarms) for s in scores),
    )
