from __future__ import annotations

import pytest

from check_pr_bug_test import GateError, main

URL = "https://example.invalid/issues/"


def pull(paths: list[str], closes: list[int], body: str | None = "") -> dict[str, object]:
    return {
        "number": 40,
        "body": body,
        "files": [{"path": path, "additions": 1, "deletions": 0} for path in paths],
        "closingIssuesReferences": [
            {"id": f"I_{number}", "number": number, "url": f"{URL}{number}"} for number in closes
        ],
    }


def issue(number: int, labels: list[str]) -> dict[str, object]:
    return {"number": number, "labels": [{"id": "L", "name": name} for name in labels]}


class Recorded:
    def __init__(self, pr: dict[str, object], issues: dict[int, list[str]]) -> None:
        self.pr = pr
        self.issues = issues
        self.asked: list[list[str]] = []

    def __call__(self, arguments: list[str]) -> object:
        self.asked.append(arguments)
        if arguments[0] == "pr":
            return self.pr
        number = int(arguments[2].removeprefix(URL))
        return issue(number, self.issues[number])


def run(pr: dict[str, object], issues: dict[int, list[str]]) -> int:
    return main(["check_pr_bug_test.py", "40"], Recorded(pr, issues))


def test_a_bug_fix_with_no_test_change_fails(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(pull(["scripts/x.py"], [21]), {21: ["bug"]}) == 1
    captured = capsys.readouterr()
    assert "1 labelled bug" in captured.out
    assert "fixes bug #21 and changes no test file" in captured.err
    assert "tests/, test/, __tests__/" in captured.err


def test_a_bug_fix_with_a_test_passes() -> None:
    assert run(pull(["scripts/x.py", "tests/test_x.py"], [21]), {21: ["bug"]}) == 0


@pytest.mark.parametrize(
    "path",
    [
        "src/lib/clock.test.ts",
        "app/components/Alarm.spec.tsx",
        "src/__tests__/clock.ts",
        "packages/core/test/clock.js",
        "pkg/clock/clock_test.go",
        "src/clock/test_clock.py",
        "lib/clock_test.py",
    ],
)
def test_a_bug_fix_whose_test_sits_beside_the_code_passes(path: str) -> None:
    assert run(pull(["src/lib/clock.ts", path], [21]), {21: ["bug"]}) == 0


@pytest.mark.parametrize(
    "path",
    [
        "scripts/testing.py",
        "src/contest/clock.ts",
        "tests.md",
        "src/attest.py",
        "docs/test_plan.md",
        "src/latest.test",
        "src/test_clock.ts",
    ],
)
def test_a_file_only_resembling_a_test_does_not_count(path: str) -> None:
    assert run(pull(["src/lib/clock.ts", path], [21]), {21: ["bug"]}) == 1


@pytest.mark.parametrize(
    "body",
    [
        "Closes #21\n\nNo reproduction: the race needs two machines.\n",
        "No reproduction: a typo in a message",
    ],
)
def test_a_bug_fix_naming_why_no_test_reproduces_it_passes(body: str) -> None:
    assert run(pull(["scripts/x.py"], [21], body), {21: ["bug"]}) == 0


@pytest.mark.parametrize(
    "body",
    [
        "No reproduction:",
        "No reproduction:   \n",
        "  No reproduction: indented",
        "no reproduction: lower case",
        "> No reproduction: quoted",
    ],
)
def test_an_empty_or_misplaced_escape_line_does_not_count(body: str) -> None:
    assert run(pull(["scripts/x.py"], [21], body), {21: ["bug"]}) == 1


def test_a_fix_for_an_issue_without_the_label_passes() -> None:
    assert run(pull(["scripts/x.py"], [23]), {23: ["enhancement"]}) == 0


def test_a_pr_closing_nothing_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(pull(["scripts/x.py"], [], None), {}) == 0
    assert "closes 0 issue(s)" in capsys.readouterr().out


def test_a_tests_directory_at_any_depth_holds_tests() -> None:
    assert run(pull(["scripts/x.py", "packages/core/tests/x.py"], [21]), {21: ["bug"]}) == 0


def test_a_file_named_like_a_tests_directory_is_not_a_test() -> None:
    assert run(pull(["scripts/x.py", "docs/tests.md", "tests"], [21]), {21: ["bug"]}) == 1


def test_every_bug_is_named(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(pull(["x.py"], [21, 22, 23]), {21: ["bug"], 22: ["docs"], 23: ["bug"]}) == 1
    assert "#21, #23" in capsys.readouterr().err


def test_each_closing_issue_is_read_by_its_url() -> None:
    recorded = Recorded(pull(["x.py"], [21]), {21: ["bug"]})
    main(["check_pr_bug_test.py", "40"], recorded)
    assert recorded.asked[1] == ["issue", "view", f"{URL}21", "--json", "number,labels"]


@pytest.mark.parametrize(
    "pr",
    [
        [],
        {"number": 40, "body": "", "files": None, "closingIssuesReferences": []},
        {"number": 40, "body": 3, "files": [], "closingIssuesReferences": []},
        {"number": 40, "body": "", "files": [{"path": 1}], "closingIssuesReferences": []},
        {"number": 40, "body": "", "files": [], "closingIssuesReferences": [{"number": 21}]},
        {"number": True, "body": "", "files": [], "closingIssuesReferences": []},
    ],
)
def test_a_pull_request_of_the_wrong_shape_exits_2(
    pr: object, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check_pr_bug_test.py", "40"], lambda _arguments: pr) == 2
    assert capsys.readouterr().err != ""


def test_an_issue_of_the_wrong_shape_exits_2() -> None:
    def reading(arguments: list[str]) -> object:
        return pull(["x.py"], [21]) if arguments[0] == "pr" else {"number": 21, "labels": "bug"}

    assert main(["check_pr_bug_test.py", "40"], reading) == 2


def test_a_failing_gh_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    def failing(_arguments: list[str]) -> object:
        raise GateError("gh: no pull request found")

    assert main(["check_pr_bug_test.py", "40"], failing) == 2
    assert "no pull request found" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [["x"], ["x", "abc"], ["x", "1", "2"]])
def test_a_bad_argument_exits_2(argv: list[str]) -> None:
    assert main(argv, lambda _arguments: {}) == 2
