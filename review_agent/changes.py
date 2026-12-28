"""What a branch changes, before its pull request: read-only git, run safely.

The review page asks this before a review starts, so it can say "invoice-coupons → main · 5 files"
and the agent can focus on those files. Only read-only git commands run. A repository's own
config can name programs for git to run (core.fsmonitor, external diff tools); those are switched
off, because the folder being reviewed is not trusted.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BASES = ("main", "master")
MAX_FILES = 200  # more than this and the list stops being useful to the agent

# Settings that stop a repository's config from making git run other programs.
SAFE = ["-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null"]


class ChangesError(ValueError):
    """A question about the branch that has a plain-words answer, such as an unknown base."""


@dataclass(frozen=True)
class Changes:
    branch: str  # "HEAD" when no branch is checked out
    base: str  # "" when there's nothing to compare with
    files: list[str] = field(default_factory=list)  # relative to the folder, existing files only
    bases: list[str] = field(default_factory=list)  # local branches you could compare with
    more: int = 0  # changed files left off the list past MAX_FILES

    def to_dict(self) -> dict:
        return {
            "branch": self.branch,
            "base": self.base,
            "files": self.files,
            "count": len(self.files) + self.more,
            "bases": self.bases,
        }


def git(folder: Path, *args: str) -> str | None:
    """Run one read-only git command in `folder`; its output, or None if it failed."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"}
    try:
        done = subprocess.run(
            ["git", *SAFE, *args],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def _names(output: str | None) -> list[str]:
    # -z separates names with NUL, so names with spaces or newlines arrive intact.
    return [n for n in (output or "").split("\0") if n]


def changes(folder: Path, base: str | None = None) -> Changes | None:
    """What the checked-out branch changes against `base` (default: main, else master).

    None when the folder isn't in a git repository (or has no commits yet). Includes uncommitted
    and new files, since that's what will be in the pull request. Deleted files are left out:
    there's nothing to read.
    """
    folder = folder.resolve()
    if git(folder, "rev-parse", "--verify", "--quiet", "HEAD") is None:
        return None
    branch = (git(folder, "rev-parse", "--abbrev-ref", "HEAD") or "HEAD").strip()
    # Branch names can't hold newlines, so one per line is safe here.
    refs = git(folder, "for-each-ref", "--format=%(refname:short)", "refs/heads") or ""
    bases = [b for b in refs.splitlines() if b]
    if base:
        if base not in bases:
            raise ChangesError(f"There's no branch called {base} here.")
    else:
        base = next((b for b in DEFAULT_BASES if b in bases), "")
        if not base:
            return Changes(branch, "", [], bases)
    since = git(folder, "merge-base", base, "HEAD")
    if since is None:
        raise ChangesError(f"{branch} and {base} have no history in common.")
    # Working tree against where the branch left the base: commits plus uncommitted work.
    tracked = git(
        folder,
        "diff",
        "--name-only",
        "--relative",
        "--no-ext-diff",
        "--no-textconv",
        "--diff-filter=d",
        "-z",
        since.strip(),
    )
    untracked = git(folder, "ls-files", "--others", "--exclude-standard", "-z")
    names = sorted({*_names(tracked), *_names(untracked)})
    files = [n for n in names if (folder / n).is_file()]
    return Changes(branch, base, files[:MAX_FILES], bases, max(0, len(files) - MAX_FILES))
