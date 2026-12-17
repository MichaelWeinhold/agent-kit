from __future__ import annotations

from pathlib import Path

import pytest

from check_adrs import CEILING, INDEX, WIDTH, index_text, main, read, shape_problems

NAME = "docs/adr/0004-one-thing-holds.md"

RESEARCH = """# 4. One thing holds

- **Status:** Accepted
- **Date:** 2026-11-28
- **Issue:** #12

In the context of a test, facing a check, we decided for one shape and against another,
to achieve a passing run, accepting a fixture.

## Context

- A fact.

## Decision

### D1 — One thing holds

It holds.

### D2 — Another thing holds

It holds too.

## Rejected alternatives

| Option | Why not | Reopens if |
|---|---|---|
| Another | it fails | never |

## Consequences

- **Good:** it passes.
- **Bad:** it is a fixture.

## Confirmation

- D1, D2: this test.

## Follow-ups

1. Nothing.

## Sources

- A source.
"""

PLAIN = RESEARCH.replace("- **Issue:** #12\n", "").split("\n## Follow-ups")[0] + "\n"

FILLER = "".join(f"- Fact {number}.\n" for number in range(CEILING))


def problems_of(text: str) -> list[str]:
    return shape_problems(NAME, 4, text)


def test_a_research_adr_in_shape_passes() -> None:
    assert problems_of(RESEARCH) == []


def test_an_adr_without_an_issue_in_shape_passes() -> None:
    assert problems_of(PLAIN) == []


@pytest.mark.parametrize(
    ("old", "new", "fragment"),
    [
        ("# 4. One thing holds", "One thing holds", "must be '# 4."),
        ("# 4. One thing holds", "# 5. One thing holds", "numbered 5"),
        ("- **Status:** Accepted\n", "", "no Status"),
        ("- **Date:** 2026-11-28\n", "", "no Date"),
        ("Accepted", "Approved", "Status 'Approved'"),
        ("Accepted", "Superseded by ADR 7", "Status 'Superseded by ADR 7'"),
        ("2026-11-28", "2026-11-31", "no calendar date"),
        ("2026-11-28", "28.11.2026", "Date '28.11.2026'"),
        ("#12", "12", "Issue '12'"),
        ("- **Issue:** #12\n", "- **Issue:** #12\n- **Owner:** me\n", "'Owner'"),
        ("- **Issue:** #12\n", "- **Issue:** #12\n- **Issue:** #13\n", "Issue 2 times"),
        (
            "- **Status:** Accepted\n- **Date:** 2026-11-28\n",
            "- **Date:** 2026-11-28\n- **Status:** Accepted\n",
            "in the order Date, Status",
        ),
        ("- **Issue:** #12\n", "- **Issue:** #12\n  continued\n", "on one line"),
        ("- **Issue:** #12\n", "- **Issue:** #12\n- **Supersedes:** ADR 0002\n", "'Supersedes'"),
        ("Accepted", "Deprecated", "Status 'Deprecated'"),
        ("facing a check", "with a check", "not a Y-statement"),
        ("accepting a fixture.", "accepting a fixture.\n\nA second one.", "second paragraph"),
        ("## Confirmation", "## Verification", "has the parts"),
        ("\n## Sources\n\n- A source.\n", "\n", "has the parts"),
        ("## Confirmation\n\n- D1, D2: this test.\n", "## Confirmation\n", "empty part"),
        ("### D2 — Another", "### D3 — Another", None),
        ("### D2 — Another", "### D1 — Another", "D1, D1"),
        ("### D1 — One thing", "### D4 — One thing", "D4, D2"),
        ("### D1 — One thing", "### D1 - One thing", "is not '### D<n> —"),
        ("| Option | Why not | Reopens if |", "| Option | Reopens if |", "the columns"),
        ("| Another | it fails | never |\n", "", "the columns"),
        ("| Option | Why not |", "| Option | For | Why not |", None),
        ("- **Bad:** it is a fixture.", "- **Good:** it is a fixture.", "no '- **Bad:**'"),
        ("- **Bad:** it is a fixture.", "- **Bad:** it is.\n- **Meh:** it is.", "neither"),
        ("- A fact.\n", "- A fact.\n" + FILLER, f"ceiling is {CEILING}"),
        ("- A fact.\n", "- " + "a" * (WIDTH - 1) + "\n", f"limit is {WIDTH}"),
        ("| Another | it fails |", "| " + "a" * WIDTH + " | it fails |", None),
        ("### D1 — One thing holds", "### D1 — One thing holds" + " a" * WIDTH, None),
        ("- A source.", "- " + "a" * (WIDTH * 2), None),
    ],
)
def test_each_rule_fails_on_its_own(old: str, new: str, fragment: str | None) -> None:
    assert old in RESEARCH
    found = problems_of(RESEARCH.replace(old, new, 1))
    if fragment is None:
        assert found == []
    else:
        assert len(found) == 1, found
        assert fragment in found[0]


def test_follow_ups_on_an_adr_without_an_issue_fail() -> None:
    found = problems_of(PLAIN + "\n## Follow-ups\n\n1. Nothing.\n")
    assert len(found) == 1
    assert "without an Issue: header" in found[0]


def test_a_lone_paragraph_with_no_y_statement_fails() -> None:
    text = PLAIN.replace(
        "In the context of a test, facing a check, we decided for one shape and against another,\n"
        "to achieve a passing run, accepting a fixture.\n\n",
        "",
    )
    found = problems_of(text)
    assert len(found) == 1
    assert "no Y-statement" in found[0]


def test_the_ceiling_counts_only_what_is_above_sources() -> None:
    assert problems_of(RESEARCH + FILLER) == []


@pytest.mark.parametrize("status", ["Proposed", "Accepted", "Rejected", "Parked"])
def test_each_status_the_operator_sets_passes(status: str) -> None:
    assert problems_of(RESEARCH.replace("Accepted", status, 1)) == []


def adr_tree(root: Path, adrs: dict[str, str]) -> Path:
    directory = root / "docs" / "adr"
    directory.mkdir(parents=True, exist_ok=True)
    for name, text in adrs.items():
        (directory / name).write_text(text, encoding="utf-8")
    return directory


def test_write_generates_the_index_and_the_check_then_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = adr_tree(
        tmp_path,
        {
            "0004-one-thing-holds.md": RESEARCH,
            "0001-a-plain-one.md": PLAIN.replace("# 4.", "# 1.").replace("One thing", "A | b"),
        },
    )
    assert main(["check_adrs.py", str(tmp_path), "--write"]) == 0
    index = (directory / INDEX).read_text(encoding="utf-8")
    assert index.splitlines()[-2:] == [
        "| [0001](0001-a-plain-one.md) | A \\| b holds | Accepted |",
        "| [0004](0004-one-thing-holds.md) | One thing holds | Accepted |",
    ]
    capsys.readouterr()
    assert main(["check_adrs.py", str(tmp_path)]) == 0
    assert "0004-one-thing-holds.md: " in capsys.readouterr().out


def test_a_missing_index_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    adr_tree(tmp_path, {"0004-one-thing-holds.md": RESEARCH})
    assert main(["check_adrs.py", str(tmp_path)]) == 1
    assert "README.md is missing" in capsys.readouterr().err


def test_a_stale_index_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    directory = adr_tree(tmp_path, {"0004-one-thing-holds.md": RESEARCH})
    records, _ = read(tmp_path)
    (directory / INDEX).write_text(index_text(records).replace("Accepted", "Proposed"), "utf-8")
    assert main(["check_adrs.py", str(tmp_path)]) == 1
    assert "not what --write generates" in capsys.readouterr().err


def test_a_misnamed_file_and_a_taken_number_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    adr_tree(
        tmp_path,
        {
            "0004-one-thing-holds.md": RESEARCH,
            "0004-the-same-number.md": RESEARCH,
            "0005-Not_A_Slug.md": RESEARCH,
            "template.md": "# N. anything\n",
        },
    )
    assert main(["check_adrs.py", str(tmp_path), "--write"]) == 1
    err = capsys.readouterr().err.splitlines()
    assert err == [
        "docs/adr/0005-Not_A_Slug.md is not named NNNN-<slug>.md, four digits and a lower-case "
        "slug. → ADR 0003, D1.",
        "docs/adr has 2 ADRs numbered 0004; each number is taken once. → ADR 0003, D1.",
    ]


def test_no_adr_directory_is_clean(tmp_path: Path) -> None:
    assert main(["check_adrs.py", str(tmp_path)]) == 0
    assert main(["check_adrs.py", str(tmp_path), "--write"]) == 0
    assert not (tmp_path / "docs").exists()


def test_an_unreadable_adr_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    directory = adr_tree(tmp_path, {})
    (directory / "0004-one-thing-holds.md").write_bytes(b"\xff\xfe\x00")
    assert main(["check_adrs.py", str(tmp_path)]) == 2
    assert "could not read the ADRs" in capsys.readouterr().err
