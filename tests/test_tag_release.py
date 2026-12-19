from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from tag_release import Version, main


def git(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")
    root = tmp_path / "work"
    root.mkdir()
    git(root, "init", "--quiet", "--initial-branch=main")
    commit(root, "chore: start")
    monkeypatch.chdir(root)
    return root


def commit(root: Path, subject: str) -> None:
    git(root, "commit", "--quiet", "--allow-empty", "--message", subject)


def tag(root: Path, name: str) -> None:
    git(root, "tag", "--annotate", name, "--message", name)


def tags_on_head(root: Path) -> list[str]:
    return git(root, "tag", "--points-at", "HEAD").splitlines()


@pytest.mark.parametrize(
    ("start", "subjects", "expected"),
    [
        (Version(0, 2, 0), ["docs(#3): reword a rule"], Version(0, 2, 1)),
        (Version(0, 2, 4), ["feat(#3): add a hook", "fix(#4): mend it"], Version(0, 2, 5)),
        (Version(0, 2, 4), ["fix(#3): mend", "chore(#77)!: rename a key"], Version(0, 3, 0)),
        (Version(0, 2, 4), ["a typo"], Version(0, 2, 5)),
        (Version(1, 2, 3), ["fix(#3): mend"], Version(1, 2, 4)),
        (Version(1, 2, 3), ["feat(#3): add", "fix(#4): mend"], Version(1, 3, 0)),
        (Version(1, 2, 3), ["feat(#3): add", "refactor!: drop a key"], Version(2, 0, 0)),
    ],
)
def test_the_next_version_follows_the_subjects(
    start: Version, subjects: list[str], expected: Version
) -> None:
    assert start.after(subjects) == expected


def test_a_bang_in_the_text_is_not_a_breaking_change() -> None:
    assert Version(0, 2, 0).after(["fix(#3): refuse a commit!: really"]) == Version(0, 2, 1)


def test_a_promotion_is_tagged_with_its_commits_subjects(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tag(repository, "v0.2.0")
    commit(repository, "fix(#5): mend a hook")
    commit(repository, "chore(#77)!: rename a key")
    assert main(["tag_release.py"]) == 0
    assert capsys.readouterr().out == "tagged v0.3.0 after v0.2.0: 2 commits\n"
    assert tags_on_head(repository) == ["v0.3.0"]
    message = git(repository, "tag", "--list", "v0.3.0", "--format=%(contents)")
    assert message == "v0.3.0\n\n- fix(#5): mend a hook\n- chore(#77)!: rename a key"


def test_a_merge_commit_counts_for_nothing(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tag(repository, "v0.2.0")
    git(repository, "switch", "--quiet", "--create", "side")
    commit(repository, "fix(#5): mend a hook")
    git(repository, "switch", "--quiet", "main")
    git(repository, "merge", "--quiet", "--no-ff", "side", "--message", "feat!: merge it")
    assert main(["tag_release.py"]) == 0
    assert capsys.readouterr().out == "tagged v0.2.1 after v0.2.0: 1 commits\n"


def test_a_tagged_head_is_not_tagged_again(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tag(repository, "v0.2.0")
    commit(repository, "fix(#5): mend a hook")
    tag(repository, "v0.2.1")
    assert main(["tag_release.py"]) == 0
    assert capsys.readouterr().out == "HEAD is already tagged v0.2.1\n"
    assert tags_on_head(repository) == ["v0.2.1"]


def test_only_merge_commits_since_the_tag_tag_nothing(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(repository, "fix(#5): mend a hook")
    tag(repository, "v0.2.0")
    merge = git(repository, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-p", "HEAD~1", "-m", "m")
    git(repository, "reset", "--quiet", "--hard", merge)
    assert main(["tag_release.py"]) == 0
    assert capsys.readouterr().out == "no commit since v0.2.0 but merge commits, nothing to tag\n"
    assert tags_on_head(repository) == []


def test_the_newest_version_wins_over_a_newer_name(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tag(repository, "v0.10.0")
    commit(repository, "fix(#5): mend")
    tag(repository, "v0.9.0")
    tag(repository, "v-scratch")
    commit(repository, "fix(#6): mend again")
    assert main(["tag_release.py"]) == 0
    assert capsys.readouterr().out == "tagged v0.10.1 after v0.10.0: 2 commits\n"


def test_a_tag_off_this_history_is_ignored(
    repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tag(repository, "v0.2.0")
    git(repository, "switch", "--quiet", "--create", "side")
    commit(repository, "chore!: elsewhere")
    tag(repository, "v0.5.0")
    git(repository, "switch", "--quiet", "main")
    commit(repository, "fix(#5): mend")
    assert main(["tag_release.py"]) == 0
    assert capsys.readouterr().out == "tagged v0.2.1 after v0.2.0: 1 commits\n"


def test_no_tag_cannot_run(repository: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["tag_release.py"]) == 2
    assert capsys.readouterr().err == "no v* tag of the form vX.Y.Z is reachable from HEAD\n"


def test_outside_a_repository_cannot_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    assert main(["tag_release.py"]) == 2
    assert "failed" in capsys.readouterr().err


def test_the_tag_is_pushed_to_the_remote(repository: Path, tmp_path: Path) -> None:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--quiet", "--bare", str(remote))
    git(repository, "remote", "add", "origin", str(remote))
    tag(repository, "v0.2.0")
    commit(repository, "feat(#5): add a hook")
    assert main(["tag_release.py", "--push", "origin"]) == 0
    assert git(remote, "tag", "--list") == "v0.2.1"
