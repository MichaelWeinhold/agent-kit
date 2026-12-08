from __future__ import annotations

import pytest

from close_finished_parent import CloseError, main


def issue(
    number: int, state: str = "OPEN", parent: int | None = None, summary: tuple[int, int] = (0, 0)
) -> dict[str, object]:
    total, completed = summary
    return {
        "number": number,
        "state": state,
        "parent": None if parent is None else {"number": parent, "title": "a parent"},
        "subIssuesSummary": {"total": total, "completed": completed, "percentCompleted": 0},
    }


class Tracker:
    def __init__(self, issues: list[dict[str, object]]) -> None:
        self.issues = {payload["number"]: payload for payload in issues}
        self.closed: list[tuple[int, str]] = []

    def read(self, number: int) -> object:
        return self.issues[number]

    def close(self, number: int, comment: str) -> None:
        self.closed.append((number, comment))
        self.issues[number] = {**self.issues[number], "state": "CLOSED"}

    def run(self, number: int) -> int:
        return main(["close_finished_parent.py", str(number)], self.read, self.close)


def test_the_last_child_closes_its_parent(capsys: pytest.CaptureFixture[str]) -> None:
    tracker = Tracker([issue(24, "CLOSED", parent=19), issue(19, summary=(3, 3))])
    assert tracker.run(24) == 0
    assert [number for number, _ in tracker.closed] == [19]
    assert "the last being #24" in tracker.closed[0][1]
    assert capsys.readouterr().out == "closed #19: all 3 sub-issues closed\n#19 has no parent\n"


def test_a_child_with_open_siblings_leaves_its_parent_open(
    capsys: pytest.CaptureFixture[str],
) -> None:
    tracker = Tracker([issue(24, "CLOSED", parent=19), issue(19, summary=(3, 2))])
    assert tracker.run(24) == 0
    assert tracker.closed == []
    assert capsys.readouterr().out == "#19 stays open: 2 of 3 sub-issues closed\n"


def test_an_issue_with_no_parent_closes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    tracker = Tracker([issue(24, "CLOSED")])
    assert tracker.run(24) == 0
    assert tracker.closed == []
    assert capsys.readouterr().out == "#24 has no parent\n"


def test_a_closed_parent_is_not_closed_again() -> None:
    tracker = Tracker([issue(24, "CLOSED", parent=19), issue(19, "CLOSED", summary=(3, 3))])
    assert tracker.run(24) == 0
    assert tracker.closed == []


def test_a_finished_parent_closes_its_own_finished_parent() -> None:
    tracker = Tracker(
        [
            issue(30, "CLOSED", parent=20),
            issue(20, parent=10, summary=(2, 2)),
            issue(10, summary=(1, 1)),
        ]
    )
    assert tracker.run(30) == 0
    assert [number for number, _ in tracker.closed] == [20, 10]


def test_the_walk_stops_at_an_unfinished_grandparent() -> None:
    tracker = Tracker(
        [
            issue(30, "CLOSED", parent=20),
            issue(20, parent=10, summary=(2, 2)),
            issue(10, summary=(2, 0)),
        ]
    )
    assert tracker.run(30) == 0
    assert [number for number, _ in tracker.closed] == [20]


class StaleTracker(Tracker):
    def close(self, number: int, comment: str) -> None:
        self.closed.append((number, comment))


def test_a_cycle_stops_at_the_depth_limit(capsys: pytest.CaptureFixture[str]) -> None:
    tracker = StaleTracker([issue(1, parent=2, summary=(1, 1)), issue(2, parent=1, summary=(1, 1))])
    assert tracker.run(1) == 0
    assert capsys.readouterr().out.endswith("stopped after 10 levels\n")


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"number": "24", "state": "OPEN", "parent": None, "subIssuesSummary": {}},
        {"number": 24, "state": "OPEN", "parent": None},
        {"number": 24, "state": "OPEN", "parent": 19, "subIssuesSummary": {"total": 0}},
        {"number": 24, "state": None, "parent": None, "subIssuesSummary": {"total": 0}},
        {
            "number": 24,
            "state": "OPEN",
            "parent": None,
            "subIssuesSummary": {"total": True, "completed": 0},
        },
    ],
)
def test_a_payload_of_the_wrong_shape_exits_2(
    payload: object, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["close_finished_parent.py", "24"], lambda _n: payload, lambda _n, _c: None) == 2
    assert capsys.readouterr().err != ""


def test_a_failing_gh_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    def failing(_number: int) -> object:
        raise CloseError("gh: not found")

    assert main(["close_finished_parent.py", "24"], failing, lambda _n, _c: None) == 2
    assert "gh: not found" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [["x"], ["x", "abc"], ["x", "1", "2"]])
def test_a_bad_argument_exits_2(argv: list[str]) -> None:
    assert main(argv, lambda _n: {}, lambda _n, _c: None) == 2
