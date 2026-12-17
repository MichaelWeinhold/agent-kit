from __future__ import annotations

from pathlib import Path

import pytest

from check_pr_adrs import main

ADR = "docs/adr/0019-a-thing-holds.md"
KIT_ADR = "docs/agent-kit/adr/0003-an-adr-has-a-shape.md"


def adr(status: str) -> str:
    return f"# 19. A thing holds\n\n- **Status:** {status}\n- **Date:** 2026-12-17\n\nText.\n"


class Recorded:
    def __init__(self, paths: list[str]) -> None:
        self.paths = paths
        self.asked: list[list[str]] = []

    def __call__(self, arguments: list[str]) -> object:
        self.asked.append(arguments)
        return {"number": 40, "files": [{"path": path, "additions": 1} for path in self.paths]}


def tree(root: Path, files: dict[str, str]) -> Path:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def run(root: Path, paths: list[str]) -> int:
    return main(["check_pr_adrs.py", "40"], Recorded(paths), root)


def test_a_proposed_adr_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tree(tmp_path, {ADR: adr("Proposed")})
    assert run(root, [ADR, "README.md"]) == 1
    captured = capsys.readouterr()
    assert "1 ADR(s), 1 Proposed" in captured.out
    assert f"{ADR} reads Status: Proposed" in captured.err


@pytest.mark.parametrize("status", ["Accepted", "Rejected", "Parked"])
def test_a_decided_adr_passes(tmp_path: Path, status: str) -> None:
    assert run(tree(tmp_path, {ADR: adr(status)}), [ADR]) == 0


def test_a_proposed_kit_adr_fails(tmp_path: Path) -> None:
    assert run(tree(tmp_path, {KIT_ADR: adr("Proposed")}), [KIT_ADR]) == 1


@pytest.mark.parametrize(
    "path",
    [
        "docs/adr/template.md",
        "docs/adr/README.md",
        "docs/adr/drafts/0019-a-thing-holds.md",
        "docs/other/0019-a-thing-holds.md",
        "0019-a-thing-holds.md",
    ],
)
def test_a_file_outside_the_adrs_passes(tmp_path: Path, path: str) -> None:
    assert run(tree(tmp_path, {path: adr("Proposed")}), [path]) == 0


def test_a_deleted_adr_passes(tmp_path: Path) -> None:
    assert run(tmp_path, [ADR]) == 0


def test_only_the_changed_adrs_are_read(tmp_path: Path) -> None:
    other = "docs/adr/0012-another.md"
    root = tree(tmp_path, {ADR: adr("Accepted"), other: adr("Proposed")})
    assert run(root, [ADR]) == 0


def test_a_payload_of_the_wrong_shape_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def reading(arguments: list[str]) -> object:
        return {"number": 40, "files": None}

    assert main(["check_pr_adrs.py", "40"], reading, tmp_path) == 2
    assert "files is NoneType, expected a list" in capsys.readouterr().err


def test_an_unreadable_adr_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / ADR).write_bytes(b"\xff\xfe\x00")
    assert run(tmp_path, [ADR]) == 2
    assert "could not read" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [["check_pr_adrs.py"], ["check_pr_adrs.py", "x"]])
def test_a_missing_number_exits_2(tmp_path: Path, argv: list[str]) -> None:
    assert main(argv, Recorded([]), tmp_path) == 2


def test_it_asks_gh_for_the_files_only(tmp_path: Path) -> None:
    recorded = Recorded([])
    assert main(["check_pr_adrs.py", "40"], recorded, tmp_path) == 0
    assert recorded.asked == [["pr", "view", "40", "--json", "number,files"]]
