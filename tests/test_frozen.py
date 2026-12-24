"""The answer key and the codebases it points at are frozen (issue #6).

If this fails, something under bench/ changed. Don't update bench/frozen.json to make it pass:
that would let a run's score be tuned after the fact. A real change needs its reason in the build
log, a new frozen.json in the same commit, and every earlier run re-scored.
"""

import json
from pathlib import Path

from review_agent.freeze import codebases_fingerprint, current, key_fingerprint

BENCH = Path(__file__).parent.parent / "bench"
FROZEN = json.loads((BENCH / "frozen.json").read_text())


def test_the_answer_key_is_unchanged():
    assert key_fingerprint() == FROZEN["answer_key_sha256"]


def test_the_codebases_are_unchanged():
    assert codebases_fingerprint() == FROZEN["codebases_sha256"]


def test_any_edit_changes_the_fingerprint(tmp_path):
    for name in ("answer_key.json",):
        (tmp_path / name).write_text((BENCH / name).read_text())
    (tmp_path / "codebases" / "c").mkdir(parents=True)
    (tmp_path / "codebases" / "c" / "a.py").write_text("x = 1\n")
    before = current(tmp_path)
    (tmp_path / "codebases" / "c" / "a.py").write_text("x = 2\n")
    assert codebases_fingerprint(tmp_path) != before["codebases_sha256"]
    (tmp_path / "answer_key.json").write_text("{}")
    assert key_fingerprint(tmp_path) != before["answer_key_sha256"]


def test_cache_files_do_not_count(tmp_path):
    (tmp_path / "codebases" / "c" / "__pycache__").mkdir(parents=True)
    (tmp_path / "codebases" / "c" / "a.py").write_text("x = 1\n")
    before = codebases_fingerprint(tmp_path)
    (tmp_path / "codebases" / "c" / "__pycache__" / "a.cpython-314.pyc").write_bytes(b"\0")
    assert codebases_fingerprint(tmp_path) == before
