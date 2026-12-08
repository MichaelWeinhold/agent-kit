from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "pre_push_checks.py"
SETTINGS = ROOT / ".claude" / "settings.json"
SHELL = "/bin/sh"
FAILING = 'import sys\nprint("failed: uv run pytest (exit 1)", file=sys.stderr)\nsys.exit(1)\n'
PASSING = 'print("passed: uv run pytest")\n'


def checkout(path: Path, runner: str | None) -> Path:
    subprocess.run(["git", "init", "--quiet", str(path)], check=True)
    if runner is not None:
        (path / "scripts").mkdir()
        (path / "scripts" / "run_checks.py").write_text(runner, encoding="utf-8")
    return path


def payload(command: str, cwd: Path) -> str:
    return json.dumps({"tool_name": "Bash", "cwd": str(cwd), "tool_input": {"command": command}})


def hook(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, check=False
    )


def bash_commands() -> list[str]:
    settings: object = json.loads(SETTINGS.read_text())
    assert isinstance(settings, dict)
    hooks = settings["hooks"]
    assert isinstance(hooks, dict)
    entries = hooks["PreToolUse"]
    assert isinstance(entries, list)
    commands: list[str] = []
    for entry in entries:
        assert isinstance(entry, dict)
        if entry.get("matcher") != "Bash":
            continue
        inner = entry["hooks"]
        assert isinstance(inner, list)
        for item in inner:
            assert isinstance(item, dict)
            command = item["command"]
            assert isinstance(command, str)
            commands.append(command)
    return commands


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push -u origin feat/x",
        "git fetch && git push origin HEAD",
        "/usr/bin/git push",
    ],
)
def test_a_push_with_a_failing_check_is_refused(tmp_path: Path, command: str) -> None:
    repo = checkout(tmp_path / "repo", FAILING)
    result = hook(payload(command, repo))
    assert result.returncode == 2
    assert "Refusing this push" in result.stderr
    assert "failed: uv run pytest" in result.stderr


def test_a_push_with_passing_checks_goes_through(tmp_path: Path) -> None:
    repo = checkout(tmp_path / "repo", PASSING)
    assert hook(payload("git push -u origin feat/x", repo)).returncode == 0


@pytest.mark.parametrize(
    "command",
    [
        "git push origin --delete feat/x",
        "git push -d origin feat/x",
        "git status",
        "git log --grep push",
        "echo git push",
    ],
)
def test_a_command_that_pushes_no_work_runs_no_check(tmp_path: Path, command: str) -> None:
    repo = checkout(tmp_path / "repo", FAILING)
    assert hook(payload(command, repo)).returncode == 0


def test_a_repository_without_the_runner_passes(tmp_path: Path) -> None:
    repo = checkout(tmp_path / "repo", None)
    assert hook(payload("git push", repo)).returncode == 0


def test_a_directory_outside_any_repository_passes(tmp_path: Path) -> None:
    assert hook(payload("git push", tmp_path)).returncode == 0


def test_git_dash_c_judges_the_named_checkout(tmp_path: Path) -> None:
    checkout(tmp_path / "failing", FAILING)
    passing = checkout(tmp_path / "passing", PASSING)
    assert hook(payload("git -C ../failing push", passing)).returncode == 2
    assert hook(payload("git -C . push", passing)).returncode == 0


@pytest.mark.parametrize(
    "stdin",
    ["not json", "[]", json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "x"}})],
)
def test_a_payload_it_does_not_judge_passes(stdin: str) -> None:
    assert hook(stdin).returncode == 0


def test_the_settings_run_the_hook_on_bash() -> None:
    assert sum("pre_push_checks.py" in command for command in bash_commands()) == 1


def test_the_command_in_the_settings_refuses_a_failing_push(tmp_path: Path) -> None:
    repo = checkout(tmp_path / "repo", FAILING)
    command = next(command for command in bash_commands() if "pre_push_checks.py" in command)
    result = subprocess.run(
        [SHELL, "-c", command],
        input=payload("git push", repo),
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
    )
    assert result.returncode == 2, result.stderr
    assert "failed: uv run pytest" in result.stderr
