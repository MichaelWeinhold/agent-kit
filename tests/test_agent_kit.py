from __future__ import annotations

import hashlib
import subprocess
import tomllib
from pathlib import Path

import pytest

from agent_kit import LOCK, MANIFEST, main

REPO_ROOT = Path(__file__).resolve().parents[1]
ITSELF = "scripts/agent_kit.py"
MANIFEST_TEXT = f"""
[ship]
"AGENTS.md" = "AGENTS.md"
".claude/skills/demo" = ".claude/skills/demo"
"shipped/CLAUDE.md" = "docs/agent-kit/CLAUDE.md"
"{ITSELF}" = "{ITSELF}"
"""
KIT_FILES = {
    "AGENTS.md": "# Rules\n",
    ".claude/skills/demo/SKILL.md": "---\nname: demo\n---\n",
    ".claude/skills/demo/references/more.md": "more\n",
    "shipped/CLAUDE.md": "# Claude Code\n",
    ITSELF: "print('kit')\n",
    "README.md": "kit only\n",
}


def git(root: Path, *arguments: str) -> str:
    return subprocess.run(
        [
            "git",
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "tag.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            *arguments,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def write(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def commit(root: Path, tag: str | None = None) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-qm", "x")
    if tag is not None:
        git(root, "tag", tag)
    return git(root, "rev-parse", "HEAD")


def repository(root: Path) -> Path:
    root.mkdir()
    git(root, "init", "-q")
    return root


@pytest.fixture
def kit(tmp_path: Path) -> Path:
    root = repository(tmp_path / "kit")
    write(root, {MANIFEST: MANIFEST_TEXT, **KIT_FILES})
    commit(root, "v1.0.0")
    return root


@pytest.fixture
def target(tmp_path: Path) -> Path:
    root = repository(tmp_path / "target")
    write(root, {"README.md": "own\n", ".gitignore": "ignored/\n"})
    commit(root)
    return root


def sync(kit: Path, target: Path, *flags: str) -> int:
    return main(["agent_kit.py", "sync", str(target), "--kit", str(kit), *flags])


def check(root: Path) -> int:
    return main(["agent_kit.py", "check", str(root)])


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_sync_writes_the_shared_files_and_the_lock(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    assert "synced 5 files at v1.0.0" in capsys.readouterr().out
    assert (target / "docs/agent-kit/CLAUDE.md").read_text(encoding="utf-8") == "# Claude Code\n"
    assert (target / ".claude/skills/demo/references/more.md").is_file()
    assert (target / "README.md").read_text(encoding="utf-8") == "own\n"
    lock = tomllib.loads((target / LOCK).read_text(encoding="utf-8"))
    assert lock["tag"] == "v1.0.0"
    assert lock["commit"] == git(kit, "rev-parse", "HEAD")
    assert lock["directories"] == [".claude/skills/demo"]
    assert lock["files"]["docs/agent-kit/CLAUDE.md"] == sha256("# Claude Code\n")
    assert set(lock["files"]) == {
        "AGENTS.md",
        ".claude/skills/demo/SKILL.md",
        ".claude/skills/demo/references/more.md",
        "docs/agent-kit/CLAUDE.md",
        ITSELF,
    }


def test_check_passes_right_after_a_sync(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    assert check(target) == 0
    assert "agent-kit v1.0.0" in capsys.readouterr().out


def test_check_fails_on_an_edited_file(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    (target / "AGENTS.md").write_text("# Rules, improved here\n", encoding="utf-8")
    assert check(target) == 1
    assert "AGENTS.md is edited" in capsys.readouterr().err


def test_check_fails_on_a_missing_file(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    (target / "docs/agent-kit/CLAUDE.md").unlink()
    assert check(target) == 1
    assert "docs/agent-kit/CLAUDE.md is missing" in capsys.readouterr().err


def test_check_fails_on_an_unlisted_file_in_a_shipped_directory(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    write(target, {".claude/skills/demo/extra.md": "mine\n", ".claude/skills/own/SKILL.md": "x"})
    assert check(target) == 1
    err = capsys.readouterr().err
    assert ".claude/skills/demo/extra.md is unlisted" in err
    assert "skills/own" not in err


def test_check_ignores_an_ignored_file_in_a_shipped_directory(kit: Path, target: Path) -> None:
    (target / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    assert sync(kit, target) == 0
    write(target, {".claude/skills/demo/__pycache__/x.pyc": "bytes"})
    assert check(target) == 0


def test_a_new_tag_removes_a_file_the_kit_no_longer_ships(kit: Path, target: Path) -> None:
    assert sync(kit, target) == 0
    (kit / ".claude/skills/demo/references/more.md").unlink()
    commit(kit, "v1.1.0")
    assert sync(kit, target) == 0
    assert not (target / ".claude/skills/demo/references").exists()
    assert (target / ".claude/skills/demo/SKILL.md").is_file()
    assert check(target) == 0


def test_sync_refuses_a_destination_outside_the_repository(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {MANIFEST: MANIFEST_TEXT + '"README.md" = "../escaped.md"\n'})
    commit(kit, "v2.0.0")
    assert sync(kit, target) == 1
    assert "'../escaped.md' is not a path inside the repository" in capsys.readouterr().err
    assert not (target.parent / "escaped.md").exists()
    assert not (target / LOCK).exists()


def test_sync_refuses_an_absolute_destination(kit: Path, target: Path) -> None:
    write(kit, {MANIFEST: MANIFEST_TEXT + f'"README.md" = "{target.parent / "abs.md"}"\n'})
    commit(kit, "v2.0.0")
    assert sync(kit, target) == 1
    assert not (target.parent / "abs.md").exists()


def test_sync_refuses_a_symlink_that_leads_out_of_the_repository(
    kit: Path, target: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (target / "docs").symlink_to(outside, target_is_directory=True)
    assert sync(kit, target) == 1
    assert "outside" in capsys.readouterr().err
    assert list(outside.iterdir()) == []
    assert not (target / "AGENTS.md").exists()


def test_sync_refuses_a_lock_that_points_outside_the_repository(
    kit: Path, target: Path, tmp_path: Path
) -> None:
    victim = tmp_path / "victim.md"
    victim.write_text("keep\n", encoding="utf-8")
    (target / LOCK).write_text(
        f'tag = "v0"\ncommit = "{"a" * 40}"\n[files]\n"../victim.md" = "{"b" * 64}"\n',
        encoding="utf-8",
    )
    assert sync(kit, target) == 1
    assert victim.read_text(encoding="utf-8") == "keep\n"


def test_sync_refuses_a_dirty_kit(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (kit / "AGENTS.md").write_text("# Rules, unfinished\n", encoding="utf-8")
    assert sync(kit, target) == 2
    assert "uncommitted changes" in capsys.readouterr().err
    assert not (target / LOCK).exists()


def test_sync_refuses_an_untagged_kit_unless_told(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {"AGENTS.md": "# Rules, urgent fix\n"})
    head = commit(kit)
    assert sync(kit, target) == 2
    assert "not at a tag" in capsys.readouterr().err
    assert sync(kit, target, "--untagged") == 0
    lock = tomllib.loads((target / LOCK).read_text(encoding="utf-8"))
    assert (lock["tag"], lock["commit"]) == ("", head)


def test_sync_ships_only_what_git_tracks(kit: Path, target: Path) -> None:
    write(kit, {".claude/skills/demo/scratch.md": "untracked\n"})
    assert sync(kit, target) == 0
    assert not (target / ".claude/skills/demo/scratch.md").exists()


def test_sync_refuses_a_target_that_is_not_a_repository_root(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (target / "sub").mkdir()
    assert sync(kit, target / "sub") == 2
    assert "not the root of a git repository" in capsys.readouterr().err


def test_sync_refuses_the_kit_itself(kit: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert sync(kit, kit) == 2
    assert "cannot sync into itself" in capsys.readouterr().err


def test_a_manifest_must_ship_its_own_checker(
    kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {MANIFEST: MANIFEST_TEXT.replace(f'"{ITSELF}" = "{ITSELF}"', "")})
    assert check(kit) == 1
    assert f"must ship {ITSELF}" in capsys.readouterr().err


def test_a_manifest_naming_an_untracked_path_fails(
    kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {MANIFEST: MANIFEST_TEXT + '"nowhere.md" = "nowhere.md"\n'})
    assert check(kit) == 1
    assert "nowhere.md, which git does not track" in capsys.readouterr().err


def test_a_manifest_landing_two_files_on_one_path_fails(
    kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {MANIFEST: MANIFEST_TEXT + '"README.md" = "AGENTS.md"\n'})
    assert check(kit) == 1
    assert "two files on AGENTS.md" in capsys.readouterr().err


def test_a_destination_may_not_overwrite_the_lock(
    kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {MANIFEST: MANIFEST_TEXT + f'"README.md" = "{LOCK}"\n'})
    assert check(kit) == 1
    assert "not a path inside the repository" in capsys.readouterr().err


def test_a_malformed_lock_fails(target: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (target / LOCK).write_text('tag = "v1"\ncommit = "short"\n[files]\n', encoding="utf-8")
    assert check(target) == 1
    assert "expected a full commit SHA" in capsys.readouterr().err


def test_a_repository_with_neither_file_cannot_be_checked(
    target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check(target) == 2
    assert f"neither {LOCK} nor {MANIFEST}" in capsys.readouterr().err


def test_this_repository_manifest_holds(capsys: pytest.CaptureFixture[str]) -> None:
    assert check(REPO_ROOT) == 0
    assert f"{MANIFEST} ships" in capsys.readouterr().out
