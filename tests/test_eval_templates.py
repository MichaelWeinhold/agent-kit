from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SHOWN = re.compile(r"`cat (?P<path>[^`]+)` shows:\n\n````markdown\n(?P<body>.*?)\n````", re.DOTALL)
PROMPTS = sorted(REPO_ROOT.glob(".claude/skills/*/evals/*/prompt.md"))
SHOWING = [prompt for prompt in PROMPTS if SHOWN.search(prompt.read_text(encoding="utf-8"))]


def test_some_case_shows_a_template() -> None:
    assert len(SHOWING) >= 2


@pytest.mark.parametrize("prompt", SHOWING, ids=lambda path: path.parent.name)
def test_a_case_shows_the_template_as_it_is(prompt: Path) -> None:
    for match in SHOWN.finditer(prompt.read_text(encoding="utf-8")):
        template = (REPO_ROOT / match["path"]).read_text(encoding="utf-8").rstrip("\n")
        assert match["body"] == template, f"{prompt} shows an outdated {match['path']}"
