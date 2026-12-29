from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest

from agent_kit import LOCK, MANIFEST, main
from check_instructions import main as check_instructions

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE = "trial"
SKILL = ".claude/skills/trial-stack"
RULE = ".claude/rules/trial.md"
MODULE_FILES = {
    "modules/trial/skills/trial-stack/SKILL.md": (
        "---\nname: trial-stack\ndescription: How a change is built on the trial stack. Use "
        "before changing a trial file.\n---\n\n# Building on the trial stack\n\n"
        "**Read the reference before changing a trial file.**\n"
    ),
    "modules/trial/skills/trial-stack/references/more.md": "# Reference\n\nA trial reference.\n",
    "modules/trial/rules/trial.md": (
        '---\npaths:\n  - "**/*.py"\n---\n\n# Trial files\n\n**Keep a trial file short.**\n'
    ),
}
MODULE_TABLE = f"""
[modules.{MODULE}]
description = "A fixture module for the end-to-end trial."

[modules.{MODULE}.ship]
"modules/trial/skills/trial-stack" = "{SKILL}"
"modules/trial/rules/trial.md" = "{RULE}"
"""
PROJECT = """[project]
name = "taker"
version = "0.1.0"
requires-python = ">=3.12"

[tool.agent-kit]
manifests = ["pyproject.toml"]

[tool.ruff]
line-length = 100
"""
CLAUDE = """@AGENTS.md
@docs/agent-kit/CLAUDE.md

# taker

What is true of this repository alone.

## Architecture rules

1. **Keep the package small.**

## Tooling

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy scripts tests .claude/hooks
uv run pytest
uv run python scripts/check_instructions.py
uv run python scripts/agent_kit.py check
uv run python scripts/check_adrs.py
```
"""
DEPENDABOT = """version: 2
updates:
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
"""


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
    ).stdout


def write(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def release(kit: Path, tag: str) -> str:
    git(kit, "add", "-A")
    git(kit, "commit", "-qm", tag)
    git(kit, "tag", tag)
    return git(kit, "rev-parse", "HEAD").strip()


def build_kit(root: Path) -> None:
    for name in git(REPO_ROOT, "ls-files", "-z").split("\0"):
        source = REPO_ROOT / name
        if name and source.is_file():
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    manifest = (root / MANIFEST).read_text(encoding="utf-8")
    write(root, {MANIFEST: manifest + MODULE_TABLE, **MODULE_FILES})
    git(root, "init", "-q")
    release(root, "v9.0.0")


def build_taker(root: Path, kit: Path) -> None:
    root.mkdir()
    git(root, "init", "-q")
    write(
        root,
        {
            "pyproject.toml": PROJECT,
            "CLAUDE.md": CLAUDE,
            "README.md": "# taker\n",
            ".github/dependabot.yml": DEPENDABOT,
            "src/taker/__init__.py": "",
            "tests/test_taker.py": "def test_nothing() -> None:\n    pass\n",
        },
    )
    for own in (".claude/settings.json", ".github/workflows/checks.yml"):
        (root / own).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / own, root / own)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "own")
    assert run("sync", str(root), "--kit", str(kit)) == 0
    git(root, "add", "-A")
    git(root, "commit", "-qm", "take the kit")


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("built")
    build_kit(root / "kit")
    build_taker(root / "taker", root / "kit")
    return root


@pytest.fixture
def kit(built: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(built / "kit", tmp_path / "kit", symlinks=True))


@pytest.fixture
def taker(built: Path, kit: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(built / "taker", tmp_path / "taker", symlinks=True))


def run(*argv: str) -> int:
    return main(["agent_kit.py", *argv])


def switch(capsys: pytest.CaptureFixture[str], *argv: str) -> dict[str, object]:
    capsys.readouterr()
    code = run(*argv, "--json")
    document = json.loads(capsys.readouterr().out)
    assert isinstance(document, dict)
    document["exit"] = code
    return document


def lock_of(taker: Path) -> dict[str, object]:
    return tomllib.loads((taker / LOCK).read_text(encoding="utf-8"))


def listed(taker: Path) -> object:
    project = tomllib.loads((taker / "pyproject.toml").read_text(encoding="utf-8"))
    return project["tool"]["agent-kit"].get("modules")


def test_a_release_lands_in_a_taking_repository_and_passes_its_checks(
    kit: Path, taker: Path
) -> None:
    commit = git(kit, "rev-parse", "HEAD").strip()
    assert run("check", str(taker)) == 0
    assert check_instructions(["check_instructions.py", str(taker)]) == 0
    assert lock_of(taker)["tag"] == "v9.0.0"
    assert lock_of(taker)["modules"] == []
    assert not (taker / SKILL).exists()
    assert not (taker / "modules").exists()
    for caller in (taker / ".github/workflows").glob("kit-*.yml"):
        assert f"@{commit} # v9.0.0" in caller.read_text(encoding="utf-8")
    assert "MichaelWeinhold/agent-kit*" in (taker / ".github/dependabot.yml").read_text(
        encoding="utf-8"
    )


def test_a_module_turns_on_and_off_at_the_locked_commit(
    kit: Path, taker: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = ("--root", str(taker), "--kit-url", str(kit))

    listing = switch(capsys, "modules", *root)
    assert listing["exit"] == 0
    offered = listing["modules"]
    assert isinstance(offered, list)
    assert {
        "name": MODULE,
        "description": "A fixture module for the end-to-end trial.",
        "enabled": False,
        "locked": False,
    } in offered

    enabled = switch(capsys, "enable", MODULE, *root)
    assert enabled["exit"] == 0
    assert enabled["changed"] is True
    assert enabled["tag"] == "v9.0.0"
    assert (taker / SKILL / "references/more.md").is_file()
    assert (taker / RULE).is_file()
    assert listed(taker) == [MODULE]
    assert lock_of(taker)["modules"] == [MODULE]
    assert run("check", str(taker)) == 0
    assert check_instructions(["check_instructions.py", str(taker)]) == 0

    again = switch(capsys, "enable", MODULE, *root)
    assert (again["exit"], again["changed"], again["written"]) == (0, False, [])

    disabled = switch(capsys, "disable", MODULE, *root)
    assert disabled["exit"] == 0
    removed = disabled["removed"]
    assert isinstance(removed, list)
    assert set(removed) == {
        f"{SKILL}/SKILL.md",
        f"{SKILL}/references/more.md",
        RULE,
    }
    assert not (taker / SKILL).exists()
    assert listed(taker) == []
    assert lock_of(taker)["modules"] == []
    assert run("check", str(taker)) == 0

    still = switch(capsys, "disable", MODULE, *root)
    assert (still["exit"], still["changed"]) == (0, False)


def test_the_web_ui_module_lands_its_copies_and_its_skill(kit: Path, taker: Path) -> None:
    assert run("enable", "web-ui", "--root", str(taker), "--kit-url", str(kit)) == 0
    landed = taker / "docs/agent-kit/web-ui"
    sources = tomllib.loads((landed / "sources.toml").read_text(encoding="utf-8"))
    copies = {entry["path"] for entry in sources["file"]}
    on_disk = {path.relative_to(landed).as_posix() for path in landed.rglob("*") if path.is_file()}
    assert len(copies) == 11
    assert on_disk == copies | {"sources.toml"}
    assert (taker / ".claude/skills/building-a-web-page/SKILL.md").is_file()
    assert not (taker / ".claude/skills/building-a-web-page/evals").exists()
    assert run("check", str(taker)) == 0
    assert check_instructions(["check_instructions.py", str(taker)]) == 0


def test_the_ui_design_module_lands_its_copies_and_its_skill(kit: Path, taker: Path) -> None:
    assert run("enable", "ui-design", "--root", str(taker), "--kit-url", str(kit)) == 0
    landed = taker / "docs/agent-kit/ui-design"
    sources = tomllib.loads((landed / "sources.toml").read_text(encoding="utf-8"))
    copies = {entry["path"] for entry in sources["file"]}
    on_disk = {path.relative_to(landed).as_posix() for path in landed.rglob("*") if path.is_file()}
    assert len(copies) == 23
    assert on_disk == copies | {"sources.toml"}
    for entry in sources["file"]:
        content = (landed / entry["path"]).read_bytes()
        assert hashlib.sha256(content).hexdigest() == entry["sha256"]
    assert (taker / ".claude/skills/designing-a-ui/SKILL.md").is_file()
    assert not (taker / ".claude/skills/designing-a-ui/evals").exists()
    assert run("check", str(taker)) == 0
    assert check_instructions(["check_instructions.py", str(taker)]) == 0


def test_a_later_release_keeps_the_module_choice_and_updates_its_files(
    kit: Path, taker: Path
) -> None:
    assert run("enable", MODULE, "--root", str(taker), "--kit-url", str(kit)) == 0
    git(taker, "add", "-A")
    git(taker, "commit", "-qm", "enable")
    write(kit, {"modules/trial/skills/trial-stack/references/more.md": "# Reference\n\nNew.\n"})
    release(kit, "v9.0.1")

    assert run("sync", str(taker), "--kit", str(kit)) == 0
    assert lock_of(taker)["tag"] == "v9.0.1"
    assert lock_of(taker)["modules"] == [MODULE]
    assert listed(taker) == [MODULE]
    assert (taker / SKILL / "references/more.md").read_text(encoding="utf-8").endswith("New.\n")
    assert run("check", str(taker)) == 0


def test_a_release_without_an_enabled_module_waits_for_its_disable(
    kit: Path, taker: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("enable", MODULE, "--root", str(taker), "--kit-url", str(kit)) == 0
    git(taker, "add", "-A")
    git(taker, "commit", "-qm", "enable")
    manifest = (kit / MANIFEST).read_text(encoding="utf-8")
    (kit / MANIFEST).write_text(manifest.replace(MODULE_TABLE, ""), encoding="utf-8")
    shutil.rmtree(kit / "modules")
    release(kit, "v9.0.2")
    capsys.readouterr()

    assert run("sync", str(taker), "--kit", str(kit)) == 1
    assert f"scripts/agent_kit.py disable {MODULE}" in capsys.readouterr().err
    assert lock_of(taker)["tag"] == "v9.0.0"

    assert run("disable", MODULE, "--root", str(taker), "--kit-url", str(kit)) == 0
    assert run("sync", str(taker), "--kit", str(kit)) == 0
    assert lock_of(taker)["tag"] == "v9.0.2"
    assert not (taker / SKILL).exists()
    assert run("check", str(taker)) == 0


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        pytest.param(
            lambda taker: (taker / RULE).write_text("edited\n", encoding="utf-8"),
            f"{RULE} is edited",
            id="an edited module file",
        ),
        pytest.param(
            lambda taker: (taker / SKILL / "references/more.md").unlink(),
            f"{SKILL}/references/more.md is missing",
            id="a missing module file",
        ),
        pytest.param(
            lambda taker: (taker / SKILL / "extra.md").write_text("x\n", encoding="utf-8"),
            f"{SKILL}/extra.md is unlisted",
            id="an unlisted file in a module directory",
        ),
        pytest.param(
            lambda taker: (taker / "pyproject.toml").write_text(
                (taker / "pyproject.toml")
                .read_text(encoding="utf-8")
                .replace(f'modules = ["{MODULE}"]', "modules = []"),
                encoding="utf-8",
            ),
            f"scripts/agent_kit.py disable {MODULE}",
            id="a list edited by hand",
        ),
    ],
)
def test_check_fails_on_a_damaged_module_in_a_taking_repository(
    kit: Path,
    taker: Path,
    damage: Callable[[Path], object],
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert run("enable", MODULE, "--root", str(taker), "--kit-url", str(kit)) == 0
    damage(taker)
    capsys.readouterr()
    assert run("check", str(taker)) == 1
    assert message in capsys.readouterr().err


FIREBASE = "firebase"
FIREBASE_SKILLS = (
    "building-on-firebase",
    "writing-firebase-security-rules",
    "deploying-to-firebase",
)
OWN_DEPLOY_SKILL = ".claude/skills/deploying-to-firebase/SKILL.md"


def shipped_by(kit: Path, module: str) -> dict[str, bytes]:
    manifest = tomllib.loads((kit / MANIFEST).read_text(encoding="utf-8"))
    ship = manifest["modules"][module]["ship"]
    assert isinstance(ship, dict)
    expected: dict[str, bytes] = {}
    for source, destination in ship.items():
        assert isinstance(source, str)
        assert isinstance(destination, str)
        origin = kit / source
        if origin.is_file():
            expected[destination] = origin.read_bytes()
            continue
        for path in sorted(origin.rglob("*")):
            relative = path.relative_to(origin)
            if path.is_file() and "evals" not in relative.parts:
                expected[f"{destination}/{relative.as_posix()}"] = path.read_bytes()
    return expected


def test_the_firebase_module_lands_every_file_and_passes_the_checks(
    kit: Path, taker: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    expected = shipped_by(kit, FIREBASE)
    copies = [path for path in expected if path.startswith("docs/agent-kit/firebase/firebase-")]
    assert len(copies) == 17
    assert "docs/agent-kit/firebase/sources.toml" in expected
    for skill in FIREBASE_SKILLS:
        assert f".claude/skills/{skill}/SKILL.md" in expected

    enabled = switch(capsys, "enable", FIREBASE, "--root", str(taker), "--kit-url", str(kit))
    assert enabled["exit"] == 0
    written = enabled["written"]
    assert isinstance(written, list)
    assert set(expected) <= set(written)
    for path, content in expected.items():
        assert (taker / path).read_bytes() == content
    assert not list(taker.glob(".claude/skills/*/evals"))
    assert listed(taker) == [FIREBASE]
    assert lock_of(taker)["modules"] == [FIREBASE]
    assert run("check", str(taker)) == 0
    assert check_instructions(["check_instructions.py", str(taker)]) == 0


def test_enabling_firebase_refuses_over_a_repositorys_own_deploy_skill(
    kit: Path, taker: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        taker,
        {
            OWN_DEPLOY_SKILL: (
                "---\nname: deploying-to-firebase\ndescription: How this repository "
                "deploys. Use before a deploy.\n---\n\n# Deploying\n\n"
                "**Deploy from the pipeline.**\n"
            )
        },
    )
    git(taker, "add", "-A")
    git(taker, "commit", "-qm", "own deploy skill")

    refused = switch(capsys, "enable", FIREBASE, "--root", str(taker), "--kit-url", str(kit))
    assert refused["exit"] == 1
    problems = refused["problems"]
    assert isinstance(problems, list)
    assert any(f"would overwrite {OWN_DEPLOY_SKILL}" in str(problem) for problem in problems)
    assert git(taker, "status", "--porcelain", "--untracked-files=all") == ""
    assert lock_of(taker)["modules"] == []
