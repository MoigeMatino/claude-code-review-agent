"""Read-only, and only inside the codebase under review.

The agent is given just Read, Glob and Grep. This guard checks every call before it runs:
paths must stay inside the review root, and secrets files are never read.
"""

from __future__ import annotations

import fnmatch
from pathlib import Path

READ_ONLY_TOOLS = ("Read", "Glob", "Grep")
SECRET_PATTERNS = (".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*", "*.p12")


def _inside(root: Path, raw: str) -> Path | None:
    path = Path(raw)
    resolved = (path if path.is_absolute() else root / path).resolve()
    return resolved if resolved == root or root in resolved.parents else None


def check_tool_call(root: Path, tool: str, args: dict) -> str | None:
    """Return why a call is refused, or None if it may run."""
    if tool not in READ_ONLY_TOOLS:
        return f"{tool} is not available: this review is read-only"
    for key in ("file_path", "path"):
        if key in args and args[key]:
            target = _inside(root, str(args[key]))
            if target is None:
                return f"{args[key]} is outside the codebase under review"
            if any(fnmatch.fnmatch(target.name, p) for p in SECRET_PATTERNS):
                return f"{target.name} may hold secrets, so it is not read"
    pattern = str(args.get("pattern", "")) if tool == "Glob" else ""
    if pattern.startswith(("/", "~")) or ".." in Path(pattern).parts:
        return "glob patterns must stay inside the codebase under review"
    return None
