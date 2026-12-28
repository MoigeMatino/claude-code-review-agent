"""The README's table of contents lists every section, and every link in it lands on one."""

import re
from pathlib import Path

README = (Path(__file__).parents[1] / "README.md").read_text()


def slug(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def test_the_contents_list_every_section_in_order():
    sections = [h for h in re.findall(r"^## (.+)$", README, re.M) if h != "Contents"]
    contents = README.split("## Contents", 1)[1].split("\n## ", 1)[0]
    listed = re.findall(r"^- \[(.+?)\]\(#(.+?)\)$", contents, re.M)
    assert [name for name, _ in listed] == sections
    assert all(anchor == slug(name) for name, anchor in listed)
