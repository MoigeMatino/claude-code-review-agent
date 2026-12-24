import json
from pathlib import Path

from review_agent.findings import CATEGORIES, SEVERITIES

BENCH = Path(__file__).parent.parent / "bench"
KEY = json.loads((BENCH / "answer_key.json").read_text())


def test_every_bug_points_at_real_lines():
    for bug in KEY["bugs"]:
        source = BENCH / "codebases" / bug["codebase"] / bug["file"]
        start, end = bug["lines"]
        assert source.is_file(), bug["id"]
        assert 1 <= start <= end <= len(source.read_text().splitlines()), bug["id"]


def test_ids_are_unique_and_values_valid():
    ids = [b["id"] for b in KEY["bugs"]]
    assert len(ids) == len(set(ids)) == 15
    for bug in KEY["bugs"]:
        assert bug["category"] in CATEGORIES and bug["severity"] in SEVERITIES, bug["id"]


def test_the_clean_codebase_has_no_planted_bugs():
    assert KEY["clean"] == ["ratelimit"]
    assert not [b for b in KEY["bugs"] if b["codebase"] in KEY["clean"]]


def test_the_agent_cannot_read_the_answers():
    """The agent reviews one codebase folder at a time; the key and the proof tests sit outside."""
    for codebase in (BENCH / "codebases").iterdir():
        assert not list(codebase.rglob("answer_key*")), codebase.name
        assert "planted" not in " ".join(p.read_text() for p in codebase.rglob("*.py")).lower()
