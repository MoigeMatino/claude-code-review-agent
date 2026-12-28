"""Colour contrast in both themes, from the page's CSS: 4.5:1 for text, 3:1 for marks (WCAG AA)."""

import re
from pathlib import Path

import pytest

CSS = (Path(__file__).parents[1] / "review_agent" / "web" / "static" / "app.css").read_text()

# (colour, background): every pair the page uses for text.
TEXT = [
    ("text", "bg"),
    ("text", "surface"),
    ("text", "sunk"),
    ("heading", "bg"),
    ("heading", "surface"),
    ("muted", "bg"),
    ("muted", "surface"),
    ("muted", "sunk"),
    ("faint", "bg"),
    ("faint", "surface"),
    ("faint", "sunk"),  # line numbers, finished steps
    ("teal", "bg"),
    ("teal", "surface"),
    ("on-teal", "teal"),
    ("teal-ink", "teal-soft"),
    ("fix", "fix-soft"),
    ("worth", "worth-soft"),
    ("later", "later-soft"),  # group chips
    ("fix", "surface"),
    ("later", "surface"),
    ("later", "bg"),  # errors, ticks, "What you did well"
    ("text", "worth-soft"),
    ("teal", "worth-soft"),  # the demo notes and their link
]
# (colour, background): marks that carry meaning without words: bars, dots.
MARKS = [("fix", "surface"), ("worth", "surface"), ("later", "surface"), ("teal", "surface")]


def tokens(block: str) -> dict[str, str]:
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", block))


LIGHT = tokens(re.findall(r":root \{(.*?)\}", CSS, re.S)[0])
DARK = LIGHT | tokens(re.findall(r":root \{(.*?)\}", CSS, re.S)[1])


def luminance(hex_colour: str) -> float:
    def channel(v: str) -> float:
        c = int(v, 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(hex_colour[i : i + 2]) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: str, b: str) -> float:
    hi, lo = sorted([luminance(a), luminance(b)], reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
@pytest.mark.parametrize("fg,bg", TEXT)
def test_text_is_readable(theme, fg, bg):
    assert ratio(theme[fg], theme[bg]) >= 4.5, f"{fg} on {bg}: {ratio(theme[fg], theme[bg]):.2f}"


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
@pytest.mark.parametrize("fg,bg", MARKS)
def test_marks_are_visible(theme, fg, bg):
    assert ratio(theme[fg], theme[bg]) >= 3, f"{fg} on {bg}: {ratio(theme[fg], theme[bg]):.2f}"


def test_the_ratio_is_computed_right():
    assert round(ratio("#000000", "#ffffff"), 1) == 21.0
    assert round(ratio("#777777", "#ffffff"), 2) == 4.48  # the classic near miss
