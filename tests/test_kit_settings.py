from __future__ import annotations

import re
from pathlib import Path

import pytest

from kit_settings import KIT_CHECKS, Settings, SettingsError, settings

REPO_ROOT = Path(__file__).resolve().parents[1]


def project(root: Path, content: str) -> Path:
    (root / "pyproject.toml").write_text(content, encoding="utf-8")
    return root


def test_a_repository_without_pyproject_takes_the_defaults(tmp_path: Path) -> None:
    assert settings(tmp_path) == Settings()


def test_a_pyproject_without_the_table_takes_the_defaults(tmp_path: Path) -> None:
    root = project(tmp_path, '[project]\nname = "x"\n\n[tool.ruff]\nline-length = 100\n')
    assert settings(root) == Settings(("pyproject.toml",), KIT_CHECKS)


def test_the_table_sets_each_fact(tmp_path: Path) -> None:
    root = project(
        tmp_path,
        """
[tool.agent-kit]
manifests = ["pyproject.toml", "Cargo.toml"]
required-checks = [
    "checks / check",
    "checks / secrets",
    "checks / image",
    "kit / closing-references",
    "kit / dependencies",
    "kit / bug-test",
]
""",
    )
    found = settings(root)
    assert found.manifests == ("pyproject.toml", "Cargo.toml")
    assert "checks / image" in found.required_checks
    assert found.modules == ()


def test_the_table_names_the_modules(tmp_path: Path) -> None:
    root = project(tmp_path, '[tool.agent-kit]\nmodules = ["ui", "firebase"]\n')
    assert settings(root).modules == ("ui", "firebase")


@pytest.mark.parametrize(
    ("content", "named"),
    [
        pytest.param("[tool\n", "not TOML", id="not toml"),
        pytest.param('tool = "x"\n', "[tool]", id="tool not a table"),
        pytest.param('[tool]\nagent-kit = "x"\n', "must be a table", id="table not a table"),
        pytest.param("[tool.agent-kit]\nhistroy = 'x'\n", "histroy", id="unknown key"),
        pytest.param(
            "[tool.agent-kit]\nhistory = 'docs/history/'\n", "history", id="history refused"
        ),
        pytest.param("[tool.agent-kit]\nmanifests = 'x'\n", "list", id="manifests not a list"),
        pytest.param("[tool.agent-kit]\nmanifests = [3]\n", "list", id="manifest not text"),
        pytest.param("[tool.agent-kit]\nmanifests = ['go.mod']\n", "go.mod", id="unread kind"),
        pytest.param(
            "[tool.agent-kit]\nrequired-checks = ['checks / check']\n",
            "kit / bug-test",
            id="a kit gate left out",
        ),
        pytest.param("[tool.agent-kit]\nmodules = 'ui'\n", "list", id="modules not a list"),
        pytest.param("[tool.agent-kit]\nmodules = ['']\n", "list", id="module name empty"),
        pytest.param(
            "[tool.agent-kit]\nmodules = ['ui', 'ui']\n", "names ui twice", id="module twice"
        ),
    ],
)
def test_a_malformed_table_raises(tmp_path: Path, content: str, named: str) -> None:
    with pytest.raises(SettingsError, match=re.escape(named)):
        settings(project(tmp_path, content))


def test_the_real_pyproject_reads() -> None:
    assert settings(REPO_ROOT).required_checks == KIT_CHECKS
