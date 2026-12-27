from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from merge_gate import GH, GIT, STATUS, UV, Ran, main, run

NUMBER = 7
ENVIRONMENT = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}
OPERATOR: dict[str, object] = {"login": "the-operator", "is_bot": False}
DEPENDABOT: dict[str, object] = {"login": "app/dependabot", "is_bot": True}
GREEN_RUN: dict[str, object] = {
    "__typename": "CheckRun",
    "name": "check",
    "status": "COMPLETED",
    "conclusion": "SUCCESS",
}


def git(cwd: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=cwd, env=ENVIRONMENT, capture_output=True, text=True, check=True
    ).stdout.strip()


def commit(root: Path, name: str, content: str = "x\n") -> str:
    (root / name).write_text(content, encoding="utf-8")
    git(root, "add", "-f", name)
    git(root, "commit", "--quiet", "-m", name)
    return git(root, "rev-parse", "HEAD")


@dataclass
class Repository:
    root: Path
    head: str

    def advance_main(self) -> None:
        git(self.root, "switch", "--quiet", "main")
        commit(self.root, "later.txt")
        git(self.root, "push", "--quiet", "origin", "main")

    def trees(self) -> list[str]:
        return [
            line
            for line in git(self.root, "worktree", "list", "--porcelain").splitlines()
            if line.startswith("worktree ")
        ]


@pytest.fixture
def repository(tmp_path: Path) -> Repository:
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--quiet", "--bare", "-b", "main", str(origin))
    root = tmp_path / "root"
    git(tmp_path, "clone", "--quiet", str(origin), str(root))
    git(root, "switch", "--quiet", "-c", "main")
    commit(root, ".gitignore", ".env\n")
    git(root, "push", "--quiet", "origin", "main")
    git(root, "switch", "--quiet", "-c", "feat/x")
    head = commit(root, "change.txt")
    git(root, "push", "--quiet", "origin", f"HEAD:refs/pull/{NUMBER}/head")
    git(root, "switch", "--quiet", "main")
    return Repository(root, head)


@dataclass
class Fake:
    head: str
    author: dict[str, object] = field(default_factory=lambda: OPERATOR)
    state: str = "OPEN"
    rollup: list[object] = field(default_factory=list)
    codes: dict[str, int] = field(default_factory=dict)
    ran: list[tuple[str, str]] = field(default_factory=list)
    posted: list[list[str]] = field(default_factory=list)
    payload: object = None

    def __call__(self, arguments: Sequence[str], cwd: Path, stdin: str | None) -> Ran:
        words = list(arguments)
        if words[0] == GIT:
            return run(words, cwd, stdin)
        if words[0] == GH and words[1:3] == ["pr", "view"]:
            payload = self.payload
            if payload is None:
                payload = {
                    "number": NUMBER,
                    "state": self.state,
                    "headRefOid": self.head,
                    "baseRefName": "main",
                    "author": self.author,
                    "statusCheckRollup": self.rollup,
                }
            return Ran(0, json.dumps(payload), "")
        if words[0] == GH and words[1] == "api":
            self.posted.append(words)
            return Ran(0, "", "")
        assert words[0] == UV
        script = words[3]
        at = git(cwd, "rev-parse", "HEAD")
        self.ran.append((" ".join(words[3:]), at))
        return Ran(self.codes.get(script, 0), "", f"{script} said no")


def gate(repository: Repository, fake: Fake) -> int:
    return main(["merge_gate.py", str(NUMBER), str(repository.root)], fake)


def test_a_clean_head_passes_and_posts_the_status(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(repository.head)
    assert gate(repository, fake) == 0
    assert fake.ran == [
        ("scripts/run_checks.py .", repository.head),
        (f"scripts/check_pr_closes.py {NUMBER} .", repository.head),
        (f"scripts/check_dependencies.py {NUMBER} .", repository.head),
        (f"scripts/check_pr_bug_test.py {NUMBER}", repository.head),
    ]
    [posted] = fake.posted
    assert f"repos/{{owner}}/{{repo}}/statuses/{repository.head}" in posted
    assert f"context={STATUS}" in posted
    assert "state=success" in posted
    assert repository.trees() == [f"worktree {repository.root}"]
    assert f"posted {STATUS} on {repository.head}" in capsys.readouterr().out


def test_a_head_behind_its_base_fails_before_any_check(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    repository.advance_main()
    fake = Fake(repository.head)
    assert gate(repository, fake) == 1
    assert fake.ran == []
    assert fake.posted == []
    assert "does not contain origin/main" in capsys.readouterr().err


@pytest.mark.parametrize(
    "script",
    [
        "scripts/run_checks.py",
        "scripts/check_pr_closes.py",
        "scripts/check_dependencies.py",
        "scripts/check_pr_bug_test.py",
    ],
)
def test_a_failing_step_fails_the_gate_and_posts_nothing(
    repository: Repository, script: str, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(repository.head, codes={script: 1})
    assert gate(repository, fake) == 1
    assert len(fake.ran) == 4
    assert fake.posted == []
    assert repository.trees() == [f"worktree {repository.root}"]
    assert f"failed: uv run python {script}" in capsys.readouterr().err


def test_a_step_that_cannot_run_exits_2_and_removes_the_worktree(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(repository.head, codes={"scripts/check_pr_closes.py": 2})
    assert gate(repository, fake) == 2
    assert fake.posted == []
    assert repository.trees() == [f"worktree {repository.root}"]
    assert "could not run (exit 2)" in capsys.readouterr().err


def test_a_tracked_secret_fails_the_gate(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    git(repository.root, "switch", "--quiet", "feat/x")
    head = commit(repository.root, ".env", "TOKEN=x\n")
    git(repository.root, "push", "--quiet", "--force", "origin", f"HEAD:refs/pull/{NUMBER}/head")
    fake = Fake(head)
    assert gate(repository, fake) == 1
    assert fake.posted == []
    assert ".env tracked in git" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("rollup", "named"),
    [
        pytest.param([], "no CI check has reported", id="no checks"),
        pytest.param(
            [{**GREEN_RUN, "name": "test", "conclusion": "FAILURE"}], "test", id="a failed run"
        ),
        pytest.param(
            [{**GREEN_RUN, "name": "lint", "status": "IN_PROGRESS", "conclusion": None}],
            "lint",
            id="a run in progress",
        ),
        pytest.param(
            [{"__typename": "StatusContext", "context": "ci/x", "state": "PENDING"}],
            "ci/x",
            id="a pending status",
        ),
    ],
)
def test_dependabot_needs_green_ci_at_the_head(
    repository: Repository,
    rollup: list[object],
    named: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = Fake(repository.head, author=DEPENDABOT, rollup=rollup)
    assert gate(repository, fake) == 1
    assert fake.ran == []
    assert fake.posted == []
    assert named in capsys.readouterr().err


def test_dependabot_with_green_ci_passes(repository: Repository) -> None:
    rollup: list[object] = [
        GREEN_RUN,
        {**GREEN_RUN, "name": "optional", "conclusion": "SKIPPED"},
        {"__typename": "StatusContext", "context": STATUS, "state": "PENDING"},
    ]
    fake = Fake(repository.head, author=DEPENDABOT, rollup=rollup)
    assert gate(repository, fake) == 0
    assert len(fake.posted) == 1


def test_an_operators_pull_request_ignores_its_ci(repository: Repository) -> None:
    fake = Fake(repository.head, rollup=[{**GREEN_RUN, "conclusion": "FAILURE"}])
    assert gate(repository, fake) == 0


@pytest.mark.parametrize("state", ["CLOSED", "MERGED"])
def test_a_pull_request_that_is_not_open_fails(
    repository: Repository, state: str, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake(repository.head, state=state)
    assert gate(repository, fake) == 1
    assert fake.posted == []
    assert f"is {state.lower()}" in capsys.readouterr().err


def test_a_head_that_moved_exits_2(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = Fake("0" * 40)
    assert gate(repository, fake) == 2
    assert fake.posted == []
    assert "run the gate again" in capsys.readouterr().err


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param([], id="not an object"),
        pytest.param({"number": NUMBER}, id="fields missing"),
        pytest.param(
            {
                "number": NUMBER,
                "state": "OPEN",
                "headRefOid": "a",
                "baseRefName": "main",
                "author": OPERATOR,
                "statusCheckRollup": [{"__typename": "Other"}],
            },
            id="an unknown check kind",
        ),
    ],
)
def test_a_payload_of_the_wrong_shape_exits_2(repository: Repository, payload: object) -> None:
    fake = Fake(repository.head, payload=payload)
    assert gate(repository, fake) == 2
    assert fake.posted == []


@pytest.mark.parametrize("argv", [["merge_gate.py"], ["merge_gate.py", "seven"]])
def test_a_missing_number_exits_2(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert main(argv) == 2
    assert "usage:" in capsys.readouterr().err
