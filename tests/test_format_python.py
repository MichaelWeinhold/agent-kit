from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "format_python.py"
SETTINGS = ROOT / ".claude" / "settings.json"
SHELL = "/bin/sh"
MATCHER = "Edit|Write"
UNFORMATTED = "x  =  [1,2]\n"
FORMATTED = "x = [1, 2]\n"
UV = shutil.which("uv")


def payload(target: Path | str, cwd: Path, tool: str = "Write") -> str:
    return json.dumps(
        {"tool_name": tool, "cwd": str(cwd), "tool_input": {"file_path": str(target)}}
    )


def hook(stdin: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def project(path: Path, environment: bool = True) -> Path:
    path.mkdir()
    (path / "pyproject.toml").write_text('[project]\nname = "p"\nversion = "0"\n')
    if environment:
        assert UV is not None
        subprocess.run([UV, "venv", "--quiet", str(path / ".venv")], check=True)
    return path


def written(path: Path, text: str = UNFORMATTED) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def hook_commands() -> list[str]:
    settings: object = json.loads(SETTINGS.read_text())
    assert isinstance(settings, dict)
    hooks = settings["hooks"]
    assert isinstance(hooks, dict)
    entries = hooks["PostToolUse"]
    assert isinstance(entries, list)
    commands: list[str] = []
    for entry in entries:
        assert isinstance(entry, dict)
        if entry.get("matcher") != MATCHER:
            continue
        inner = entry["hooks"]
        assert isinstance(inner, list)
        for item in inner:
            assert isinstance(item, dict)
            command = item["command"]
            assert isinstance(command, str)
            commands.append(command)
    return commands


@pytest.mark.parametrize("tool", ["Edit", "Write"])
def test_a_python_file_in_a_project_is_formatted(tmp_path: Path, tool: str) -> None:
    root = project(tmp_path / "p")
    target = written(root / "src" / "a.py")
    assert hook(payload(target, root, tool)).returncode == 0
    assert target.read_text() == FORMATTED


def test_a_relative_path_is_read_against_the_cwd(tmp_path: Path) -> None:
    root = project(tmp_path / "p")
    target = written(root / "a.py")
    assert hook(payload("a.py", root)).returncode == 0
    assert target.read_text() == FORMATTED


def test_a_file_outside_a_project_is_left_as_it_is(tmp_path: Path) -> None:
    target = written(tmp_path / "loose" / "a.py")
    assert hook(payload(target, tmp_path)).returncode == 0
    assert target.read_text() == UNFORMATTED


def test_a_project_without_an_environment_is_left_as_it_is(tmp_path: Path) -> None:
    root = project(tmp_path / "p", environment=False)
    target = written(root / "a.py")
    assert hook(payload(target, root)).returncode == 0
    assert target.read_text() == UNFORMATTED
    assert not (root / ".venv").exists()


def test_a_file_of_another_type_is_left_as_it_is(tmp_path: Path) -> None:
    root = project(tmp_path / "p")
    target = written(root / "notes.md")
    assert hook(payload(target, root)).returncode == 0
    assert target.read_text() == UNFORMATTED


def test_another_tool_is_left_alone(tmp_path: Path) -> None:
    root = project(tmp_path / "p")
    target = written(root / "a.py")
    assert hook(payload(target, root, "NotebookEdit")).returncode == 0
    assert target.read_text() == UNFORMATTED


def test_a_file_ruff_cannot_parse_passes_unchanged(tmp_path: Path) -> None:
    root = project(tmp_path / "p")
    target = written(root / "a.py", "def (:\n")
    assert hook(payload(target, root)).returncode == 0
    assert target.read_text() == "def (:\n"


def test_a_missing_uv_passes(tmp_path: Path) -> None:
    root = project(tmp_path / "p")
    target = written(root / "a.py")
    result = hook(payload(target, root), env={"PATH": str(tmp_path / "empty")})
    assert result.returncode == 0
    assert target.read_text() == UNFORMATTED


@pytest.mark.parametrize(
    "stdin",
    [
        "not json",
        "[]",
        json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}}),
        json.dumps({"tool_name": "Write", "tool_input": "a.py"}),
        json.dumps({"tool_name": "Write", "tool_input": {}}),
        json.dumps({"tool_name": "Write", "tool_input": {"file_path": "/nowhere/a.py"}}),
    ],
)
def test_a_payload_it_does_not_judge_passes(stdin: str) -> None:
    assert hook(stdin).returncode == 0


def test_the_settings_run_the_formatter_once() -> None:
    assert len(hook_commands()) == 1


def test_the_command_in_the_settings_formats_a_file(tmp_path: Path) -> None:
    root = project(tmp_path / "p")
    target = written(root / "a.py")
    result = subprocess.run(
        [SHELL, "-c", hook_commands()[0]],
        input=payload(target, root),
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
    )
    assert result.returncode == 0, result.stderr
    assert target.read_text() == FORMATTED
