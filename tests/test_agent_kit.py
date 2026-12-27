from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest

from agent_kit import LOCK, MANIFEST, OFF_MAIN, Source, gated, main, payload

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


EVAL_CASE = ".claude/skills/demo/evals/a-case/prompt.md"


def test_sync_writes_no_eval_case_of_a_shipped_skill(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(kit, {EVAL_CASE: "plan it\n"})
    commit(kit, "v1.1.0")
    assert sync(kit, target) == 0
    assert "synced 5 files at v1.1.0" in capsys.readouterr().out
    assert not (target / ".claude/skills/demo/evals").exists()
    assert EVAL_CASE not in tomllib.loads((target / LOCK).read_text(encoding="utf-8"))["files"]
    assert check(target) == 0


def test_sync_removes_the_eval_cases_an_older_lock_lists(kit: Path, target: Path) -> None:
    assert sync(kit, target) == 0
    write(target, {EVAL_CASE: "plan it\n"})
    lock = (target / LOCK).read_text(encoding="utf-8")
    listed = f'"{EVAL_CASE}" = "{sha256("plan it\n")}"\n'
    (target / LOCK).write_text(lock.replace("[files]\n", f"[files]\n{listed}"), encoding="utf-8")
    assert check(target) == 0
    write(kit, {EVAL_CASE: "plan it\n"})
    commit(kit, "v1.1.0")
    assert sync(kit, target) == 0
    assert not (target / ".claude/skills/demo/evals").exists()
    assert EVAL_CASE not in tomllib.loads((target / LOCK).read_text(encoding="utf-8"))["files"]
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


def test_sync_run_in_a_taking_repository_names_a_kit_clone_at_its_tag(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    capsys.readouterr()
    assert sync(target, target) == 2
    err = capsys.readouterr().err
    assert "cannot sync into itself" not in err
    assert f"{target} takes the kit at v1.0.0" in err
    assert "a clean kit clone at v1.0.0" in err
    assert "--kit" in err


def test_check_names_a_kit_clone_at_the_tag_for_a_missing_file(
    kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(kit, target) == 0
    (target / "AGENTS.md").unlink()
    capsys.readouterr()
    assert check(target) == 1
    err = capsys.readouterr().err
    assert "AGENTS.md is missing" in err
    assert "a clean kit clone at v1.0.0" in err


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


def test_this_repository_ships_every_adr_into_the_kit_adr_directory() -> None:
    listed = git(REPO_ROOT, "ls-files", "docs/adr").splitlines()
    shipped = {str(file.source): str(file.destination) for file in payload(Source(REPO_ROOT)).files}
    assert "docs/adr/template.md" in listed
    assert {name: shipped.get(name) for name in listed} == {
        name: name.replace("docs/adr/", "docs/agent-kit/adr/") for name in listed
    }


def test_writing_an_adr_names_the_template_where_the_kit_and_a_taking_repository_have_it() -> None:
    skill = (REPO_ROOT / ".claude/skills/writing-an-adr/SKILL.md").read_text(encoding="utf-8")
    named = {f"{folder}template.md" for folder in re.findall(r"`([\w./-]*adr/)", skill)}
    landed = {file.destination.as_posix() for file in payload(Source(REPO_ROOT)).files}
    assert any((REPO_ROOT / name).is_file() for name in named)
    assert named & landed, f"step 2 names {sorted(named)}, and sync lands none of them"


@pytest.fixture
def adr_kit(kit: Path) -> Path:
    write(
        kit,
        {
            MANIFEST: MANIFEST_TEXT + '"docs/adr" = "docs/agent-kit/adr"\n',
            "docs/adr/0001-one.md": "# 1. One\n\nSee ADR 0002.\n",
            "docs/adr/template.md": "# N. Title\n",
        },
    )
    commit(kit, "v1.1.0")
    return kit


def test_sync_lands_the_kit_adrs_in_their_own_directory(adr_kit: Path, target: Path) -> None:
    write(target, {"docs/adr/0001-own.md": "# 1. Own\n"})
    assert sync(adr_kit, target) == 0
    assert (
        (target / "docs/agent-kit/adr/0001-one.md")
        .read_text(encoding="utf-8")
        .endswith("See ADR 0002.\n")
    )
    assert (target / "docs/agent-kit/adr/template.md").is_file()
    assert (target / "docs/adr/0001-own.md").read_text(encoding="utf-8") == "# 1. Own\n"
    assert check(target) == 0


@pytest.mark.parametrize(
    ("files", "message"),
    [
        pytest.param(
            {"docs/agent-kit/adr/0001-one.md": "# 1. One, amended\n"}, "is edited", id="edited"
        ),
        pytest.param({"docs/agent-kit/adr/0016-own.md": "# 16. Own\n"}, "is unlisted", id="added"),
    ],
)
def test_check_fails_on_a_kit_adr_changed_in_the_taking_repository(
    adr_kit: Path,
    target: Path,
    files: dict[str, str],
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert sync(adr_kit, target) == 0
    write(target, files)
    assert check(target) == 1
    assert f"{next(iter(files))} {message}" in capsys.readouterr().err


KIT_REPOSITORY = "owner/kit"
CALLER = ".github/workflows/kit-gate.yml"
CALLER_TEXT = "on:\n  pull_request:\n\njobs:\n  kit:\n    uses: ./.github/workflows/gate.yml\n"
CALLS = f'repository = "{KIT_REPOSITORY}"\ncallers = ["{CALLER}"]\n\n'
DEPENDABOT = """version: 2
updates:
  - package-ecosystem: "uv"
    directory: "/"

  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
"""
IGNORED = f'    ignore:\n      - dependency-name: "{KIT_REPOSITORY}*"\n'


@pytest.fixture
def calling_kit(kit: Path) -> Path:
    write(
        kit,
        {
            MANIFEST: CALLS + MANIFEST_TEXT,
            CALLER: CALLER_TEXT,
            ".github/workflows/gate.yml": "on:\n  workflow_call:\n",
        },
    )
    commit(kit, "v1.1.0")
    return kit


def test_sync_writes_each_caller_pinned_to_the_locked_commit(
    calling_kit: Path, target: Path
) -> None:
    assert sync(calling_kit, target) == 0
    head = git(calling_kit, "rev-parse", "HEAD")
    written = (target / CALLER).read_text(encoding="utf-8")
    assert f"    uses: {KIT_REPOSITORY}/.github/workflows/gate.yml@{head} # v1.1.0\n" in written
    assert not (target / ".github/workflows/gate.yml").exists()
    lock = tomllib.loads((target / LOCK).read_text(encoding="utf-8"))
    assert lock["repository"] == KIT_REPOSITORY
    assert lock["callers"] == [CALLER]
    assert CALLER not in lock["files"]


def test_an_untagged_sync_pins_without_a_comment(calling_kit: Path, target: Path) -> None:
    write(calling_kit, {"README.md": "changed\n"})
    head = commit(calling_kit)
    assert sync(calling_kit, target, "--untagged") == 0
    assert f"gate.yml@{head}\n" in (target / CALLER).read_text(encoding="utf-8")


def test_check_passes_on_pinned_callers(
    calling_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(calling_kit, target) == 0
    assert check(target) == 0
    assert "1 callers pinned" in capsys.readouterr().out


def test_check_fails_on_a_caller_pinned_elsewhere(
    calling_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(calling_kit, target) == 0
    head = git(calling_kit, "rev-parse", "HEAD")
    caller = target / CALLER
    caller.write_text(caller.read_text(encoding="utf-8").replace(head, "a" * 40))
    assert check(target) == 1
    err = capsys.readouterr().err
    assert f"{CALLER} calls .github/workflows/gate.yml at {'a' * 40}" in err
    assert "ADR 0013, D2" in err


def test_check_fails_on_another_workflow_pinning_the_kit_elsewhere(
    calling_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(calling_kit, target) == 0
    write(target, {".github/workflows/own.yaml": f"    uses: {KIT_REPOSITORY}/x.yml@v1\n"})
    assert check(target) == 1
    assert ".github/workflows/own.yaml calls x.yml at v1" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(lambda path: path.unlink(), "is missing", id="missing"),
        pytest.param(
            lambda path: path.write_text("jobs: {}\n", encoding="utf-8"),
            f"calls no workflow of {KIT_REPOSITORY}",
            id="unpinned",
        ),
    ],
)
def test_check_fails_on_a_missing_or_unpinned_caller(
    calling_kit: Path,
    target: Path,
    capsys: pytest.CaptureFixture[str],
    change: Callable[[Path], object],
    message: str,
) -> None:
    assert sync(calling_kit, target) == 0
    change(target / CALLER)
    assert check(target) == 1
    assert message in capsys.readouterr().err


def test_a_new_tag_removes_a_caller_the_kit_no_longer_has(calling_kit: Path, target: Path) -> None:
    assert sync(calling_kit, target) == 0
    write(calling_kit, {MANIFEST: f'repository = "{KIT_REPOSITORY}"\n\n' + MANIFEST_TEXT})
    commit(calling_kit, "v1.2.0")
    assert sync(calling_kit, target) == 0
    assert not (target / CALLER).exists()
    assert check(target) == 0


ISSUE_CALLER = ".github/workflows/kit-parent.yml"
ISSUE_CALLER_TEXT = "on:\n  issues:\n\njobs:\n  kit:\n    uses: ./.github/workflows/parent.yml\n"
LOCAL_GATE = '[tool.agent-kit]\nmain-gate = "local"\n'


@pytest.fixture
def gate_kit(kit: Path) -> Path:
    write(
        kit,
        {
            MANIFEST: f'repository = "{KIT_REPOSITORY}"\ncallers = ["{CALLER}", "{ISSUE_CALLER}"]'
            "\n\n" + MANIFEST_TEXT,
            CALLER: CALLER_TEXT,
            ISSUE_CALLER: ISSUE_CALLER_TEXT,
            ".github/workflows/gate.yml": "on:\n  workflow_call:\n",
            ".github/workflows/parent.yml": "on:\n  workflow_call:\n",
        },
    )
    commit(kit, "v1.1.0")
    return kit


def test_the_local_gate_runs_a_pull_request_caller_only_off_main_and_on_dependabot(
    gate_kit: Path, target: Path
) -> None:
    write(target, {"pyproject.toml": LOCAL_GATE})
    assert sync(gate_kit, target) == 0
    head = git(gate_kit, "rev-parse", "HEAD")
    assert (
        (target / CALLER)
        .read_text(encoding="utf-8")
        .endswith(
            f"  kit:\n    {OFF_MAIN}\n    uses: {KIT_REPOSITORY}/.github/workflows/gate.yml@{head}"
            " # v1.1.0\n"
        )
    )
    assert "if:" not in (target / ISSUE_CALLER).read_text(encoding="utf-8")
    assert check(target) == 0


def test_the_ci_gate_writes_each_caller_as_the_kit_has_it(gate_kit: Path, target: Path) -> None:
    write(target, {"pyproject.toml": '[tool.agent-kit]\nmain-gate = "ci"\n'})
    assert sync(gate_kit, target) == 0
    assert "if:" not in (target / CALLER).read_text(encoding="utf-8")
    assert check(target) == 0


@pytest.mark.parametrize(
    ("synced", "now", "message"),
    [
        pytest.param(
            "", LOCAL_GATE, "runs on every pull request into main", id="switched to local"
        ),
        pytest.param(LOCAL_GATE, "", "skips pull requests into main", id="switched to ci"),
    ],
)
def test_check_fails_on_a_caller_that_does_not_match_the_main_gate(
    gate_kit: Path,
    target: Path,
    synced: str,
    now: str,
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write(target, {"pyproject.toml": synced})
    assert sync(gate_kit, target) == 0
    write(target, {"pyproject.toml": now})
    assert check(target) == 1
    err = capsys.readouterr().err
    assert f"{CALLER} {message}" in err
    assert ISSUE_CALLER not in err
    assert "ADR 0021, D5" in err
    assert sync(gate_kit, target) == 0
    assert check(target) == 0


def test_check_fails_on_a_local_gate_removed_from_a_caller_by_hand(
    gate_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(target, {"pyproject.toml": LOCAL_GATE})
    assert sync(gate_kit, target) == 0
    caller = target / CALLER
    caller.write_text(caller.read_text(encoding="utf-8").replace(f"    {OFF_MAIN}\n", ""))
    assert check(target) == 1
    assert "runs on every pull request into main" in capsys.readouterr().err


def test_sync_refuses_an_unknown_main_gate(
    gate_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(target, {"pyproject.toml": '[tool.agent-kit]\nmain-gate = "hook"\n'})
    assert sync(gate_kit, target) == 1
    assert "main-gate" in capsys.readouterr().err
    assert not (target / CALLER).exists()


@pytest.mark.parametrize(
    ("name", "gates"),
    [
        ("kit-pr-closes.yml", True),
        ("kit-pr-bug-test.yml", True),
        ("kit-pr-dependencies.yml", True),
        ("kit-close-finished-parent.yml", False),
    ],
)
def test_the_local_gate_touches_the_kits_pull_request_callers_alone(name: str, gates: bool) -> None:
    text = (REPO_ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
    assert gated(text, "ci") == text
    local = gated(text, "local")
    assert local.count(OFF_MAIN) == (1 if gates else 0)
    assert local.replace(f"    {OFF_MAIN}\n", "") == text


def test_sync_ignores_the_kit_in_the_github_actions_entry_alone(
    calling_kit: Path, target: Path
) -> None:
    write(target, {".github/dependabot.yml": DEPENDABOT})
    assert sync(calling_kit, target) == 0
    written = (target / ".github/dependabot.yml").read_text(encoding="utf-8")
    assert written == DEPENDABOT.replace('"github-actions"\n', f'"github-actions"\n{IGNORED}')
    assert sync(calling_kit, target) == 0
    assert (target / ".github/dependabot.yml").read_text(encoding="utf-8") == written
    assert check(target) == 0


def test_sync_adds_to_an_ignore_list_already_there(calling_kit: Path, target: Path) -> None:
    existing = DEPENDABOT + '    ignore:\n    - dependency-name: "actions/stale"\n'
    write(target, {".github/dependabot.yml": existing})
    assert sync(calling_kit, target) == 0
    written = (target / ".github/dependabot.yml").read_text(encoding="utf-8")
    assert written.endswith(
        f'    ignore:\n    - dependency-name: "{KIT_REPOSITORY}*"\n'
        '    - dependency-name: "actions/stale"\n'
    )
    assert check(target) == 0


def test_sync_finds_an_entry_whose_ecosystem_is_not_its_first_key(
    calling_kit: Path, target: Path
) -> None:
    reordered = 'version: 2\nupdates:\n  - directory: "/"\n    package-ecosystem: github-actions\n'
    write(target, {".github/dependabot.yml": reordered})
    assert sync(calling_kit, target) == 0
    assert (target / ".github/dependabot.yml").read_text(encoding="utf-8") == (
        f'version: 2\nupdates:\n  - directory: "/"\n{IGNORED}'
        "    package-ecosystem: github-actions\n"
    )


def test_check_fails_when_the_ignore_is_missing(
    calling_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(calling_kit, target) == 0
    write(target, {".github/dependabot.yml": DEPENDABOT})
    assert check(target) == 1
    err = capsys.readouterr().err
    assert ".github/dependabot.yml line 6 lets Dependabot move the kit's pin" in err
    assert "ADR 0013, D3" in err


def test_a_target_without_dependabot_gets_none(calling_kit: Path, target: Path) -> None:
    assert sync(calling_kit, target) == 0
    assert not (target / ".github/dependabot.yml").exists()


@pytest.mark.parametrize(
    ("files", "message"),
    [
        pytest.param({CALLER: "jobs: {}\n"}, "no 'uses: ./<workflow>' line", id="no local uses"),
        pytest.param(
            {CALLER: CALLER_TEXT.replace("gate.yml", "absent.yml")},
            "calls .github/workflows/absent.yml, which git does not track",
            id="untracked workflow",
        ),
        pytest.param(
            {MANIFEST: CALLS.replace(KIT_REPOSITORY, "no-owner") + MANIFEST_TEXT},
            "expected owner/name",
            id="malformed repository",
        ),
        pytest.param(
            {MANIFEST: CALLS.replace(".github/workflows/", "ci/") + MANIFEST_TEXT},
            "is not in .github/workflows",
            id="caller outside workflows",
        ),
    ],
)
def test_the_kit_check_fails_on_a_caller_sync_cannot_pin(
    calling_kit: Path,
    files: dict[str, str],
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write(calling_kit, files)
    git(calling_kit, "add", "-A")
    assert check(calling_kit) == 1
    assert message in capsys.readouterr().err


MODULE_SHIP = {
    "modules/stack/skills/building": ".claude/skills/building",
    "modules/stack/rules/stack.md": ".claude/rules/stack.md",
}
MODULE_FILES = {
    "modules/stack/skills/building/SKILL.md": "---\nname: building\n---\n",
    "modules/stack/skills/building/references/more.md": "more\n",
    "modules/stack/rules/stack.md": '---\npaths:\n  - "**/*.stack"\n---\n',
}


def module_toml(name: str, ship: dict[str, str], description: str = '"A stack."') -> str:
    entries = "".join(f'"{source}" = "{target}"\n' for source, target in ship.items())
    return f"\n[modules.{name}]\ndescription = {description}\n\n[modules.{name}.ship]\n{entries}"


@pytest.fixture
def module_kit(kit: Path) -> Path:
    write(kit, {MANIFEST: MANIFEST_TEXT + module_toml("stack", MODULE_SHIP), **MODULE_FILES})
    commit(kit, "v1.1.0")
    return kit


def with_module(kit: Path, extra: str) -> int:
    write(kit, {MANIFEST: MANIFEST_TEXT + module_toml("stack", MODULE_SHIP) + extra})
    git(kit, "add", "-A")
    return check(kit)


def test_the_kit_check_passes_on_a_module_and_counts_it(
    module_kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check(module_kit) == 0
    assert "and 1 modules" in capsys.readouterr().out


def test_sync_ships_no_module_file(module_kit: Path, target: Path) -> None:
    assert sync(module_kit, target) == 0
    assert not (target / ".claude/skills/building").exists()
    assert not (target / "modules").exists()


@pytest.mark.parametrize(
    ("ship", "message"),
    [
        pytest.param(
            {"modules/stack/absent.md": ".claude/skills/building/absent.md"},
            "module other ships modules/stack/absent.md, outside modules/other/",
            id="another module's home",
        ),
        pytest.param(
            {"README.md": ".claude/rules/readme.md"},
            "module other ships README.md, outside modules/other/",
            id="outside modules",
        ),
        pytest.param(
            {"modules/other": ".claude/skills/other"},
            "module other ships modules/other, outside modules/other/",
            id="the home itself",
        ),
        pytest.param(
            {"modules/other/absent.md": ".claude/rules/absent.md"},
            "module other ships modules/other/absent.md, which git does not track",
            id="untracked",
        ),
    ],
)
def test_the_kit_check_fails_on_a_module_source_out_of_place(
    module_kit: Path,
    ship: dict[str, str],
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write(module_kit, {"modules/other/kept.md": "kept\n"})
    assert with_module(module_kit, module_toml("other", ship)) == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("destination", "message"),
    [
        pytest.param(".claude/hooks/hook.py", "A module lands only in", id="hook"),
        pytest.param(".github/workflows/x.yml", "A module lands only in", id="caller"),
        pytest.param(".claude/settings.json", "A module lands only in", id="settings"),
        pytest.param("CLAUDE.md", "A module lands only in", id="a repository's file"),
        pytest.param("pyproject.toml", "A module lands only in", id="the project file"),
        pytest.param(".claude/agents/x.md", "A module lands only in", id="another client dir"),
        pytest.param(".claude/skills/loose.md", "A module lands only in", id="skill without dir"),
        pytest.param(".claude/rules/x.py", "A module lands only in", id="rule not markdown"),
        pytest.param("scripts/agent_kit.py", "which the core ships", id="core file"),
        pytest.param(".claude/skills/demo/x.py", "which the core ships", id="core directory"),
        pytest.param(".claude/rules/stack.md", "where module stack lands too", id="two modules"),
        pytest.param("docs/agent-kit/stack/x.md", "A module lands only in", id="another's copies"),
        pytest.param("docs/agent-kit/other", "A module lands only in", id="the copies folder"),
        pytest.param("docs/agent-kit/x.md", "A module lands only in", id="beside the copies"),
        pytest.param("docs/agent-kit/CLAUDE.md", "A module lands only in", id="core claude"),
        pytest.param("docs/reference/x.md", "A module lands only in", id="a repository's docs"),
    ],
)
def test_the_kit_check_fails_on_a_module_landing_where_no_module_may(
    module_kit: Path,
    destination: str,
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write(module_kit, {"modules/other/hook.py": "print('hook')\n"})
    assert (
        with_module(module_kit, module_toml("other", {"modules/other/hook.py": destination})) == 1
    )
    err = capsys.readouterr().err
    assert f"module other lands modules/other/hook.py on {destination}" in err
    assert message in err


@pytest.mark.parametrize(
    "destination",
    [".claude/skills/other/SKILL.md", ".claude/rules/nested/other.md", "scripts/other/run.py"],
)
def test_the_kit_check_passes_a_module_landing_where_a_module_may(
    module_kit: Path, destination: str
) -> None:
    write(module_kit, {"modules/other/file": "x\n"})
    assert with_module(module_kit, module_toml("other", {"modules/other/file": destination})) == 0


COPY = "owner-guides/guides/forms.md"
COPY_TEXT = "**Don't** nest a form.\n"
CHANGED = "**Don't** nest forms.\n"
PINNED = "a" * 40


def file_table(copy: str, hashed: str, **changes: str) -> str:
    fields = {"path": copy, "repository": "owner/guides", "commit": PINNED, "sha256": hashed}
    fields.update(changes)
    return "[[file]]\n" + "".join(f'{key} = "{value}"\n' for key, value in fields.items()) + "\n"


def with_copies(kit: Path, files: dict[str, str]) -> int:
    write(kit, {f"modules/other/docs/{name}": text for name, text in files.items()})
    ship = {"modules/other/docs": "docs/agent-kit/other"}
    return with_module(kit, module_toml("other", ship))


def recorded_copy(**changes: str) -> dict[str, str]:
    return {COPY: COPY_TEXT, "sources.toml": file_table(COPY, sha256(COPY_TEXT), **changes)}


def test_the_kit_check_passes_copies_held_to_their_sources(module_kit: Path) -> None:
    assert with_copies(module_kit, recorded_copy()) == 0


@pytest.mark.parametrize(
    ("files", "message"),
    [
        pytest.param(
            {**recorded_copy(), COPY: CHANGED},
            f"modules/other/docs/{COPY} hashes to {sha256(CHANGED)}, "
            f"and modules/other/docs/sources.toml records {sha256(COPY_TEXT)}",
            id="a changed copy",
        ),
        pytest.param(
            {**recorded_copy(), "owner-guides/LICENSE": "MIT\n"},
            "module other lands modules/other/docs/owner-guides/LICENSE on "
            "docs/agent-kit/other/owner-guides/LICENSE, which modules/other/docs/sources.toml "
            "does not name",
            id="a copy with no entry",
        ),
        pytest.param(
            {
                **recorded_copy(),
                "sources.toml": file_table(COPY, sha256(COPY_TEXT))
                + file_table("owner-guides/gone.md", sha256("gone\n")),
            },
            "modules/other/docs/sources.toml names owner-guides/gone.md, which module other "
            "does not land",
            id="an entry with no copy",
        ),
        pytest.param(
            {COPY: COPY_TEXT},
            "module other lands copies in docs/agent-kit/other/ and no "
            "docs/agent-kit/other/sources.toml",
            id="no sources.toml",
        ),
        pytest.param(
            recorded_copy(commit="f86bda7"),
            "modules/other/docs/sources.toml [[file]] 1 commit is 'f86bda7', expected a full "
            "commit SHA",
            id="a short commit",
        ),
        pytest.param(
            recorded_copy(repository="guides"),
            "[[file]] 1 repository is 'guides', expected owner/name",
            id="no owner",
        ),
        pytest.param(
            recorded_copy(sha256="abc"),
            "[[file]] 1 sha256 is 'abc', expected a SHA-256",
            id="a short hash",
        ),
        pytest.param(
            recorded_copy(path="../outside.md"),
            "[[file]] 1 path '../outside.md' is not a path inside the repository",
            id="a path outside",
        ),
        pytest.param(
            recorded_copy(licence="MIT"),
            "[[file]] 1 is {",
            id="an unknown key",
        ),
        pytest.param(
            {**recorded_copy(), "sources.toml": file_table(COPY, sha256(COPY_TEXT)) * 2},
            f"modules/other/docs/sources.toml names {COPY} twice",
            id="an entry twice",
        ),
        pytest.param(
            {**recorded_copy(), "sources.toml": 'note = "x"\n'},
            "modules/other/docs/sources.toml holds no [[file]] tables",
            id="no file tables",
        ),
        pytest.param(
            {**recorded_copy(), "sources.toml": "[[file]\n"},
            "modules/other/docs/sources.toml cannot be read",
            id="not toml",
        ),
    ],
)
def test_the_kit_check_fails_on_a_copy_its_sources_do_not_hold(
    module_kit: Path,
    files: dict[str, str],
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert with_copies(module_kit, files) == 1
    assert message in capsys.readouterr().err


def test_sync_lands_a_module_s_copies_and_check_holds_them_by_the_lock(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert with_copies(module_kit, recorded_copy()) == 0
    commit(module_kit, "v1.2.0")
    choose(target, "other")
    assert sync(module_kit, target) == 0
    landed = target / "docs/agent-kit/other"
    assert (landed / COPY).read_text(encoding="utf-8") == COPY_TEXT
    assert (landed / "sources.toml").is_file()
    lock = tomllib.loads((target / LOCK).read_text(encoding="utf-8"))
    assert f"docs/agent-kit/other/{COPY}" in lock["files"]
    assert "docs/agent-kit/other" in lock["directories"]
    assert check(target) == 0
    (landed / COPY).write_text("edited\n", encoding="utf-8")
    write(target, {"docs/agent-kit/other/extra.md": "mine\n"})
    capsys.readouterr()
    assert check(target) == 1
    err = capsys.readouterr().err
    assert f"docs/agent-kit/other/{COPY} is edited" in err
    assert "docs/agent-kit/other/extra.md is unlisted in docs/agent-kit/other" in err


def test_the_kit_check_fails_on_a_module_directory_no_table_names(
    module_kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(module_kit, {"modules/orphan/SKILL.md": "x\n"})
    git(module_kit, "add", "-A")
    assert check(module_kit) == 1
    assert "modules/orphan/ has no [modules.orphan] table" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("table", "message"),
    [
        pytest.param(
            module_toml("Stack_2", MODULE_SHIP), "is not a module name", id="name not kebab"
        ),
        pytest.param(
            module_toml("other", MODULE_SHIP, '"""one\ntwo"""'), "expected one line", id="two lines"
        ),
        pytest.param(module_toml("other", MODULE_SHIP, '""'), "expected one line", id="empty"),
        pytest.param(
            "\n[modules.other]\ndescription = 'x'\n", "has no [modules.other.ship]", id="no ship"
        ),
        pytest.param(
            module_toml("other", MODULE_SHIP).replace("description", "suggest = []\ndescription"),
            "has suggest; it takes description and ship",
            id="unknown key",
        ),
        pytest.param("\nmodules = 3\n", "expected [modules.<name>] tables", id="not a table"),
    ],
)
def test_the_kit_check_fails_on_a_malformed_module_table(
    module_kit: Path, table: str, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    write(module_kit, {MANIFEST: table.lstrip("\n") + MANIFEST_TEXT})
    git(module_kit, "add", "-A")
    assert check(module_kit) == 1
    assert message in capsys.readouterr().err


def choose(target: Path, *names: str) -> None:
    listed = ", ".join(f'"{name}"' for name in names)
    write(target, {"pyproject.toml": f"[tool.agent-kit]\nmodules = [{listed}]\n"})


MODULE_DESTINATIONS = {
    ".claude/skills/building/SKILL.md",
    ".claude/skills/building/references/more.md",
    ".claude/rules/stack.md",
}


def test_sync_writes_a_listed_module_and_locks_it(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    choose(target, "stack")
    assert sync(module_kit, target) == 0
    assert "modules: stack" in capsys.readouterr().out
    assert (target / ".claude/rules/stack.md").read_text(encoding="utf-8").startswith("---")
    lock = tomllib.loads((target / LOCK).read_text(encoding="utf-8"))
    assert lock["modules"] == ["stack"]
    assert set(lock["files"]) >= MODULE_DESTINATIONS
    assert ".claude/skills/building" in lock["directories"]
    assert check(target) == 0
    assert "1 modules" in capsys.readouterr().out


def test_sync_writes_no_eval_case_of_a_module_skill(module_kit: Path, target: Path) -> None:
    write(module_kit, {"modules/stack/skills/building/evals/a-case/prompt.md": "plan it\n"})
    commit(module_kit, "v1.2.0")
    choose(target, "stack")
    assert sync(module_kit, target) == 0
    assert not (target / ".claude/skills/building/evals").exists()
    assert set(tomllib.loads((target / LOCK).read_text(encoding="utf-8"))["files"]) >= (
        MODULE_DESTINATIONS
    )
    assert check(target) == 0
    assert check(module_kit) == 0


def test_check_fails_on_an_edited_or_unlisted_module_file(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    choose(target, "stack")
    assert sync(module_kit, target) == 0
    write(target, {".claude/rules/stack.md": "mine\n", ".claude/skills/building/extra.md": "x"})
    assert check(target) == 1
    err = capsys.readouterr().err
    assert ".claude/rules/stack.md is edited" in err
    assert ".claude/skills/building/extra.md is unlisted" in err


def test_dropping_a_module_fails_check_until_sync_removes_its_files(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    choose(target, "stack")
    assert sync(module_kit, target) == 0
    choose(target)
    capsys.readouterr()
    assert check(target) == 1
    err = capsys.readouterr().err
    assert "modules in pyproject.toml lists none, and agent-kit.lock has stack" in err
    assert "Run `uv run python scripts/agent_kit.py disable stack`" in err
    assert sync(module_kit, target) == 0
    assert not (target / ".claude/skills/building").exists()
    assert not (target / ".claude/rules").exists()
    assert tomllib.loads((target / LOCK).read_text(encoding="utf-8"))["modules"] == []
    assert check(target) == 0


def test_check_fails_on_a_module_listed_and_never_synced(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(module_kit, target) == 0
    choose(target, "stack")
    assert check(target) == 1
    assert "lists stack, and agent-kit.lock has none" in capsys.readouterr().err


def test_sync_refuses_a_module_the_kit_does_not_have(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    choose(target, "stack", "firebase")
    assert sync(module_kit, target) == 1
    err = capsys.readouterr().err
    assert "names firebase, which the kit at v1.1.0 does not have" in err
    assert "its modules are: stack" in err
    assert not (target / LOCK).exists()
    assert not (target / "AGENTS.md").exists()


def test_check_fails_on_a_malformed_module_list(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(module_kit, target) == 0
    write(target, {"pyproject.toml": "[tool.agent-kit]\nmodules = 'stack'\n"})
    assert check(target) == 1
    assert "must be a list" in capsys.readouterr().err


def test_a_lock_without_a_modules_line_reads_as_none(module_kit: Path, target: Path) -> None:
    assert sync(module_kit, target) == 0
    text = (target / LOCK).read_text(encoding="utf-8")
    (target / LOCK).write_text(text.replace("modules = []\n", ""), encoding="utf-8")
    assert "modules" not in (target / LOCK).read_text(encoding="utf-8")
    assert check(target) == 0


OWN = "the repository's own\n"


@pytest.mark.parametrize(
    "own",
    [
        pytest.param("AGENTS.md", id="a core file"),
        pytest.param(".claude/skills/demo/SKILL.md", id="a file in a shipped directory"),
    ],
)
def test_a_first_sync_refuses_to_overwrite_a_repository_file(
    module_kit: Path, target: Path, own: str, capsys: pytest.CaptureFixture[str]
) -> None:
    write(target, {own: OWN})
    assert sync(module_kit, target) == 1
    err = capsys.readouterr().err
    assert f"sync would overwrite {own}, which agent-kit.lock does not list" in err
    assert "Nothing was written" in err
    assert (target / own).read_text(encoding="utf-8") == OWN
    assert not (target / LOCK).exists()
    assert not (target / "docs/agent-kit/CLAUDE.md").exists()


def test_enabling_a_module_refuses_to_overwrite_a_repository_file(
    module_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(module_kit, target) == 0
    locked = (target / LOCK).read_bytes()
    write(target, {".claude/rules/stack.md": OWN})
    choose(target, "stack")
    assert sync(module_kit, target) == 1
    assert "sync would overwrite .claude/rules/stack.md" in capsys.readouterr().err
    assert (target / ".claude/rules/stack.md").read_text(encoding="utf-8") == OWN
    assert not (target / ".claude/skills/building").exists()
    assert (target / LOCK).read_bytes() == locked


def test_sync_refuses_an_overwrite_before_removing_a_dropped_module(
    module_kit: Path, target: Path
) -> None:
    choose(target, "stack")
    assert sync(module_kit, target) == 0
    write(module_kit, {MANIFEST: MANIFEST_TEXT + '"NEW.md" = "NEW.md"\n', "NEW.md": "new\n"})
    commit(module_kit, "v1.2.0")
    write(target, {"NEW.md": OWN})
    choose(target)
    assert sync(module_kit, target) == 1
    assert (target / ".claude/rules/stack.md").is_file()
    assert (target / "NEW.md").read_text(encoding="utf-8") == OWN


def test_sync_takes_over_a_file_that_already_matches(module_kit: Path, target: Path) -> None:
    write(target, {"AGENTS.md": KIT_FILES["AGENTS.md"]})
    assert sync(module_kit, target) == 0
    assert check(target) == 0


PROJECT_TEXT = '[project]\nname = "taker"\n\n[tool.agent-kit]\nmanifests = ["pyproject.toml"]\n'


@pytest.fixture
def taken(module_kit: Path, target: Path) -> Path:
    write(target, {"pyproject.toml": PROJECT_TEXT})
    assert sync(module_kit, target) == 0
    commit(target)
    write(module_kit, {"modules/stack/rules/stack.md": "moved on\n"})
    commit(module_kit, "v1.2.0")
    return target


def cli(target: Path, kit: Path | str, *arguments: str) -> int:
    url = kit if isinstance(kit, str) else f"file://{kit}"
    return main(["agent_kit.py", *arguments, "--root", str(target), "--kit-url", url])


def as_json(capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    loaded = json.loads(capsys.readouterr().out)
    assert isinstance(loaded, dict)
    return loaded


def listed_modules(target: Path) -> object:
    return tomllib.loads((target / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "agent-kit"
    ].get("modules")


def test_modules_lists_each_module_of_the_locked_commit_and_whether_it_is_on(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert cli(taken, module_kit, "modules") == 0
    out = capsys.readouterr().out
    assert "agent-kit v1.1.0" in out
    assert "off  stack  A stack." in out
    assert cli(taken, module_kit, "modules", "--json") == 0
    assert as_json(capsys) == {
        "command": "modules",
        "tag": "v1.1.0",
        "commit": git(module_kit, "rev-parse", "v1.1.0"),
        "modules": [
            {"name": "stack", "description": "A stack.", "enabled": False, "locked": False}
        ],
        "problems": [],
    }


def test_reading_the_locked_commit_changes_no_branch_file_fetch_head_or_depth(
    module_kit: Path, taken: Path
) -> None:
    head = git(taken, "rev-parse", "HEAD")
    branches = git(taken, "branch", "--all")
    assert cli(taken, module_kit, "modules") == 0
    assert git(taken, "rev-parse", "HEAD") == head
    assert git(taken, "branch", "--all") == branches
    assert git(taken, "status", "--porcelain") == ""
    assert not (taken / ".git/FETCH_HEAD").exists()
    assert git(taken, "rev-parse", "--is-shallow-repository") == "false"


def test_enable_writes_the_module_at_the_locked_commit_and_keeps_the_version(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    locked = tomllib.loads((taken / LOCK).read_text(encoding="utf-8"))
    capsys.readouterr()
    assert cli(taken, module_kit, "enable", "stack") == 0
    assert "enabled stack at v1.1.0" in capsys.readouterr().out
    assert (taken / ".claude/rules/stack.md").read_text(encoding="utf-8") == MODULE_FILES[
        "modules/stack/rules/stack.md"
    ]
    assert (taken / ".claude/skills/building/references/more.md").is_file()
    lock = tomllib.loads((taken / LOCK).read_text(encoding="utf-8"))
    assert (lock["tag"], lock["commit"]) == (locked["tag"], locked["commit"])
    assert lock["modules"] == ["stack"]
    assert listed_modules(taken) == ["stack"]
    project = tomllib.loads((taken / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"] == {"name": "taker"}
    assert project["tool"]["agent-kit"]["manifests"] == ["pyproject.toml"]
    assert check(taken) == 0


def test_disable_removes_the_module_and_its_list_entry(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(taken, module_kit, "enable", "stack") == 0
    capsys.readouterr()
    assert cli(taken, module_kit, "disable", "stack", "--json") == 0
    report = as_json(capsys)
    assert report["changed"] is True
    assert report["modules"] == []
    assert ".claude/rules/stack.md" in str(report["removed"])
    assert not (taken / ".claude/skills/building").exists()
    assert not (taken / ".claude/rules").exists()
    assert listed_modules(taken) == []
    assert check(taken) == 0


@pytest.mark.parametrize("command", ["enable", "disable"])
def test_a_switch_already_in_place_exits_0_and_changes_nothing(
    module_kit: Path, taken: Path, command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    if command == "enable":
        assert cli(taken, module_kit, "enable", "stack") == 0
    before = {
        path: path.read_bytes()
        for path in taken.rglob("*")
        if ".git" not in path.parts and path.is_file()
    }
    capsys.readouterr()
    assert cli(taken, module_kit, command, "stack", "--json") == 0
    report = as_json(capsys)
    assert report["changed"] is False
    assert report["written"] == report["removed"] == report["problems"] == []
    after = {
        path: path.read_bytes()
        for path in taken.rglob("*")
        if ".git" not in path.parts and path.is_file()
    }
    assert after == before
    assert cli(taken, module_kit, command, "stack") == 0
    assert f"stack is {command}d at v1.1.0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("command", "edited"),
    [
        pytest.param("enable", "AGENTS.md", id="enable over an edited core file"),
        pytest.param("enable", ".claude/rules/stack.md", id="enable over an edited module file"),
        pytest.param("disable", "AGENTS.md", id="disable over an edited core file"),
        pytest.param("disable", ".claude/rules/stack.md", id="disable over an edited module file"),
    ],
)
def test_a_switch_refuses_while_a_locked_file_is_edited_and_writes_nothing(
    module_kit: Path,
    taken: Path,
    command: str,
    edited: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli(taken, module_kit, "enable", "stack") == 0
    commit(taken)
    write(taken, {edited: "work in progress\n"})
    before = {
        path: path.read_bytes()
        for path in taken.rglob("*")
        if ".git" not in path.parts and path.is_file()
    }
    capsys.readouterr()
    assert cli(taken, module_kit, command, "stack", "--json") == 1
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert f"{edited} is edited" in report["problems"][0]
    assert f"{edited} is edited" in captured.err
    after = {
        path: path.read_bytes()
        for path in taken.rglob("*")
        if ".git" not in path.parts and path.is_file()
    }
    assert after == before


def test_enable_of_a_module_the_kit_lacks_names_the_listing_command(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert cli(taken, module_kit, "enable", "firebase", "--json") == 1
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert report["command"] == "enable"
    assert "has no module firebase; its modules are: stack" in report["problems"][0]
    assert "scripts/agent_kit.py modules`" in captured.err
    assert listed_modules(taken) is None


def test_disable_drops_a_listed_name_the_kit_lacks(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(taken, {"pyproject.toml": PROJECT_TEXT + 'modules = ["gone"]\n'})
    capsys.readouterr()
    assert cli(taken, module_kit, "modules") == 1
    assert "`uv run python scripts/agent_kit.py disable gone`" in capsys.readouterr().err
    assert cli(taken, module_kit, "enable", "stack") == 1
    assert "Run `uv run python scripts/agent_kit.py disable gone`" in capsys.readouterr().err
    assert cli(taken, module_kit, "disable", "gone") == 0
    assert listed_modules(taken) == []
    assert check(taken) == 0


def test_enable_refuses_to_overwrite_a_repository_file_and_writes_nothing(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(taken, {".claude/rules/stack.md": OWN})
    locked = (taken / LOCK).read_bytes()
    capsys.readouterr()
    assert cli(taken, module_kit, "enable", "stack") == 1
    assert "sync would overwrite .claude/rules/stack.md" in capsys.readouterr().err
    assert (taken / ".claude/rules/stack.md").read_text(encoding="utf-8") == OWN
    assert (taken / LOCK).read_bytes() == locked
    assert listed_modules(taken) is None


def test_a_failed_fetch_exits_2_and_writes_nothing(
    module_kit: Path, taken: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    locked = (taken / LOCK).read_bytes()
    capsys.readouterr()
    missing = f"file://{tmp_path / 'absent'}"
    assert cli(taken, missing, "enable", "stack", "--json") == 2
    captured = capsys.readouterr()
    assert "could not be fetched from" in json.loads(captured.out)["problems"][0]
    assert "pass --kit-url" in captured.err
    assert (taken / LOCK).read_bytes() == locked
    assert listed_modules(taken) is None


def test_a_failed_fetch_ends_git_error_with_one_full_stop(
    module_kit: Path, taken: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    missing = f"file://{tmp_path / 'absent'}"
    assert cli(taken, missing, "modules", "--json") == 2
    problem = json.loads(capsys.readouterr().out)["problems"][0]
    assert "exists. Check the network" in problem
    assert ".. " not in problem


def test_a_commit_already_fetched_needs_no_network(
    module_kit: Path, taken: Path, tmp_path: Path
) -> None:
    assert cli(taken, module_kit, "modules") == 0
    assert cli(taken, f"file://{tmp_path / 'absent'}", "enable", "stack") == 0


def test_the_kit_is_fetched_from_the_repository_the_lock_names(
    calling_kit: Path, target: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(calling_kit, target) == 0
    git(
        target,
        "config",
        f"url.file://{calling_kit}.insteadOf",
        f"https://github.com/{KIT_REPOSITORY}.git",
    )
    capsys.readouterr()
    assert main(["agent_kit.py", "modules", "--root", str(target)]) == 0
    assert "agent-kit v1.1.0" in capsys.readouterr().out


def test_a_lock_naming_no_repository_needs_a_kit_url(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert main(["agent_kit.py", "modules", "--root", str(taken)]) == 2
    assert "names no kit repository" in capsys.readouterr().err


def test_the_kit_enables_no_module_for_itself(
    module_kit: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(module_kit, module_kit, "enable", "stack") == 2
    assert "enables no module for itself" in capsys.readouterr().err


@pytest.mark.parametrize(
    "project",
    [
        pytest.param("", id="an empty project file"),
        pytest.param('[project]\nname = "taker"', id="no table, no newline"),
        pytest.param(PROJECT_TEXT, id="table without the key"),
        pytest.param(
            PROJECT_TEXT + 'modules = [\n  "old",  # a ] in a comment\n]\n\n[tool.ruff]\nx = 1\n',
            id="multi-line value and a later table",
        ),
    ],
)
def test_enable_writes_the_list_into_any_project_shape(
    module_kit: Path, taken: Path, project: str
) -> None:
    write(taken, {"pyproject.toml": project})
    if "old" in project:
        assert cli(taken, module_kit, "disable", "old") == 0
        assert listed_modules(taken) == []
    assert cli(taken, module_kit, "enable", "stack") == 0
    loaded = tomllib.loads((taken / "pyproject.toml").read_text(encoding="utf-8"))
    assert loaded["tool"]["agent-kit"]["modules"] == ["stack"]
    if "name" in project:
        assert loaded["project"] == {"name": "taker"}
    if "ruff" in project:
        assert loaded["tool"]["ruff"] == {"x": 1}
    assert check(taken) == 0


def test_a_project_shape_it_cannot_edit_is_named_and_left_alone(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dotted = '[tool]\nagent-kit.manifests = ["pyproject.toml"]\n'
    write(taken, {"pyproject.toml": dotted})
    capsys.readouterr()
    assert cli(taken, module_kit, "enable", "stack") == 1
    assert 'Set its modules to ["stack"] by hand' in capsys.readouterr().err
    assert (taken / "pyproject.toml").read_text(encoding="utf-8") == dotted
    assert not (taken / ".claude/rules/stack.md").exists()


def test_check_names_enable_for_a_module_listed_and_never_written(
    module_kit: Path, taken: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(taken, {"pyproject.toml": PROJECT_TEXT + 'modules = ["stack"]\n'})
    capsys.readouterr()
    assert check(taken) == 1
    assert "Run `uv run python scripts/agent_kit.py enable stack`" in capsys.readouterr().err
    assert cli(taken, module_kit, "enable", "stack") == 0
    assert check(taken) == 0
