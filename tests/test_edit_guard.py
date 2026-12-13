from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / ".claude" / "hooks" / "edit_guard.py"
SETTINGS = ROOT / ".claude" / "settings.json"
SHELL = "/bin/sh"
MATCHER = "Edit|Write|NotebookEdit"


def payload(target: Path | str, cwd: Path, tool: str = "Edit") -> str:
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    return json.dumps({"tool_name": tool, "cwd": str(cwd), "tool_input": {key: str(target)}})


def guard(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GUARD)], input=stdin, capture_output=True, text=True, check=False
    )


def git(arguments: list[str], cwd: Path) -> None:
    subprocess.run(["git", *arguments], cwd=cwd, check=True, capture_output=True)


def repository(path: Path, branch: str) -> Path:
    subprocess.run(["git", "init", "--quiet", "--initial-branch", branch, str(path)], check=True)
    return path


def founded(path: Path, branch: str) -> Path:
    repository(path, branch)
    git(
        [
            "-c",
            "user.email=tests@example.invalid",
            "-c",
            "user.name=Tests",
            "commit",
            "--quiet",
            "--allow-empty",
            "-m",
            "founding",
        ],
        path,
    )
    return path


def hook_commands() -> list[str]:
    settings: object = json.loads(SETTINGS.read_text())
    assert isinstance(settings, dict)
    hooks = settings["hooks"]
    assert isinstance(hooks, dict)
    entries = hooks["PreToolUse"]
    assert isinstance(entries, list)
    commands: list[str] = []
    for entry in entries:
        assert isinstance(entry, dict)
        if entry.get("matcher") != MATCHER:
            continue
        inner = entry["hooks"]
        assert isinstance(inner, list)
        for hook in inner:
            assert isinstance(hook, dict)
            command = hook["command"]
            assert isinstance(command, str)
            commands.append(command)
    return commands


@pytest.mark.parametrize("branch", ["main", "production"])
def test_an_edit_on_a_protected_branch_is_refused(tmp_path: Path, branch: str) -> None:
    checkout = repository(tmp_path / "checkout", branch)
    result = guard(payload(checkout / "AGENTS.md", checkout))
    assert result.returncode == 2
    assert f"its checkout is on {branch}" in result.stderr


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
def test_every_editing_tool_is_judged(tmp_path: Path, tool: str) -> None:
    checkout = repository(tmp_path / "checkout", "main")
    assert guard(payload(checkout / "notes.ipynb", checkout, tool)).returncode == 2


def test_an_unrenamed_worktree_branch_is_refused(tmp_path: Path) -> None:
    checkout = repository(tmp_path / "checkout", "worktree-edit-guard")
    result = guard(payload(checkout / "AGENTS.md", checkout))
    assert result.returncode == 2
    assert "git branch -m <type>/<shortname>" in result.stderr


@pytest.mark.parametrize("branch", ["feat/x", "fix/x", "chore/x", "docs/x", "ci/x"])
def test_an_edit_on_a_feature_branch_passes(tmp_path: Path, branch: str) -> None:
    checkout = repository(tmp_path / "checkout", branch)
    assert guard(payload(checkout / "AGENTS.md", checkout)).returncode == 0


def test_a_new_file_in_a_new_directory_is_judged_by_its_checkout(tmp_path: Path) -> None:
    checkout = repository(tmp_path / "checkout", "main")
    assert guard(payload(checkout / "a" / "b" / "new.py", checkout, "Write")).returncode == 2


def test_a_relative_path_is_read_against_the_cwd(tmp_path: Path) -> None:
    checkout = repository(tmp_path / "checkout", "main")
    assert guard(payload("AGENTS.md", checkout)).returncode == 2


def test_a_feature_worktree_inside_a_checkout_on_main_passes(tmp_path: Path) -> None:
    checkout = founded(tmp_path / "checkout", "main")
    worktree = checkout / ".claude" / "worktrees" / "x"
    git(["worktree", "add", "--quiet", "-b", "feat/x", str(worktree)], checkout)
    assert guard(payload(worktree / "AGENTS.md", checkout)).returncode == 0
    assert guard(payload(worktree / "AGENTS.md", worktree)).returncode == 0


def test_the_checkout_on_main_is_refused_from_inside_a_worktree(tmp_path: Path) -> None:
    checkout = founded(tmp_path / "checkout", "main")
    worktree = checkout / ".claude" / "worktrees" / "x"
    git(["worktree", "add", "--quiet", "-b", "feat/x", str(worktree)], checkout)
    assert guard(payload(checkout / "AGENTS.md", worktree)).returncode == 2


def test_a_path_outside_any_repository_passes(tmp_path: Path) -> None:
    checkout = repository(tmp_path / "checkout", "main")
    outside = tmp_path / "scratchpad"
    outside.mkdir()
    assert guard(payload(outside / "notes.md", checkout, "Write")).returncode == 0


def test_another_repository_on_main_passes(tmp_path: Path) -> None:
    checkout = repository(tmp_path / "checkout", "feat/x")
    other = repository(tmp_path / "other", "main")
    assert guard(payload(other / "README.md", checkout)).returncode == 0


def test_a_detached_head_passes(tmp_path: Path) -> None:
    checkout = founded(tmp_path / "checkout", "main")
    git(["checkout", "--quiet", "--detach"], checkout)
    assert guard(payload(checkout / "AGENTS.md", checkout)).returncode == 0


@pytest.mark.parametrize(
    "stdin",
    [
        "not json",
        "[]",
        json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}}),
        json.dumps({"tool_name": "Edit", "tool_input": "AGENTS.md"}),
        json.dumps({"tool_name": "Edit", "tool_input": {}}),
    ],
)
def test_a_payload_it_does_not_judge_passes(stdin: str) -> None:
    assert guard(stdin).returncode == 0


def test_the_settings_run_the_edit_guard_once() -> None:
    assert len(hook_commands()) == 1


def test_the_command_in_the_settings_refuses_an_edit_on_main(tmp_path: Path) -> None:
    checkout = repository(tmp_path / "checkout", "main")
    result = subprocess.run(
        [SHELL, "-c", hook_commands()[0]],
        input=payload(checkout / "AGENTS.md", checkout),
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
    )
    assert result.returncode == 2, result.stderr
    assert "its checkout is on main" in result.stderr
