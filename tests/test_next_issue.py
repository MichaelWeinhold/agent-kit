from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from check_issue_umbrellas import AuditError
from next_issue import (
    CLAIMS,
    Claims,
    Clock,
    Listing,
    claim_next,
    issues_from,
    judge,
    main,
    pulls_from,
)

AT = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
OPERATOR = "the-operator"
OPERATOR_AUTHOR: dict[str, object] = {
    "id": "U_operator",
    "is_bot": False,
    "login": OPERATOR,
    "name": "",
}
STRANGER: dict[str, object] = {"id": "U_stranger", "is_bot": False, "login": "stranger", "name": ""}
DEPENDABOT: dict[str, object] = {"is_bot": True, "login": "app/dependabot"}


def issue(
    number: int,
    *,
    labels: tuple[str, ...] = ("chore",),
    blocked_by: tuple[tuple[int, str], ...] = (),
    children: int = 0,
    author: dict[str, object] | None = None,
) -> dict[str, object]:
    return {
        "number": number,
        "author": OPERATOR_AUTHOR if author is None else author,
        "title": f"Chore: issue {number}",
        "labels": [{"id": f"LA_{name}", "name": name, "color": "c5def5"} for name in labels],
        "blockedBy": {
            "nodes": [{"number": blocker, "state": state} for blocker, state in blocked_by],
            "totalCount": len(blocked_by),
        },
        "subIssuesSummary": {"completed": 0, "percentCompleted": 0, "total": children},
    }


def pull(
    number: int, title: str, *, author: dict[str, object] | None = None, forked: bool = False
) -> dict[str, object]:
    return {
        "number": number,
        "title": title,
        "author": OPERATOR_AUTHOR if author is None else author,
        "isCrossRepository": forked,
    }


def round_trip(entries: list[dict[str, object]]) -> object:
    parsed: object = json.loads(json.dumps(entries))
    return parsed


def listing(
    issues: list[dict[str, object]], pulls: list[dict[str, object]] | None = None
) -> Listing:
    def load(_: Path, kind: str) -> object:
        return round_trip(issues if kind == "issue" else pulls or [])

    return load


def reasons_for(
    issues: list[dict[str, object]], pulls: list[dict[str, object]] | None = None
) -> dict[int, tuple[str, ...]]:
    verdicts = judge(
        issues_from(round_trip(issues)),
        pulls_from(round_trip(pulls or []), OPERATOR),
        {},
        OPERATOR,
    )
    return {verdict.issue.number: verdict.reasons for verdict in verdicts}


def run(argv: list[str], found: Listing, clock: Clock = lambda: AT) -> int:
    return main(argv, found, clock, lambda _: OPERATOR)


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def worktrees(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    git(first, "init", "--quiet", "--initial-branch=main")
    git(first, "commit", "--quiet", "--allow-empty", "-m", "initial")
    git(first, "worktree", "add", "--quiet", "-b", "other", str(second))
    return first, second


def test_an_open_unblocked_leaf_issue_is_free() -> None:
    assert reasons_for([issue(5)]) == {5: ()}


def test_a_parked_issue_is_not_free() -> None:
    assert reasons_for([issue(5, labels=("future",))])[5] == ("parked — labelled future",)


def test_an_open_blocker_holds_an_issue_and_a_closed_one_does_not() -> None:
    found = reasons_for([issue(5, blocked_by=((3, "OPEN"), (2, "CLOSED")))])
    assert found[5] == ("waits for #3",)
    assert reasons_for([issue(5, blocked_by=((2, "CLOSED"),))])[5] == ()


def test_an_umbrella_is_not_free() -> None:
    assert reasons_for([issue(5, children=2)])[5] == (
        "an umbrella of 2 sub-issues — work its children",
    )


def test_an_open_pull_request_naming_the_issue_holds_it() -> None:
    found = reasons_for(
        [issue(5), issue(55)],
        [pull(9, "Chore(#5): the work"), pull(10, "chore: bump a dependency")],
    )
    assert found == {5: ("pull request #9 is open",), 55: ()}


def test_every_reason_is_listed() -> None:
    found = reasons_for([issue(5, labels=("future",), children=1)], [pull(9, "Feat(#5): x")])
    assert len(found[5]) == 3


def test_candidates_come_in_ascending_number() -> None:
    issues = issues_from(round_trip([issue(9), issue(3), issue(7)]))
    assert [found.number for found in issues] == [3, 7, 9]


def test_a_listing_of_the_wrong_shape_exits_2(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])

    def wrong(_: Path, kind: str) -> object:
        return {"issues": []} if kind == "issue" else []

    assert run(["next_issue.py"], wrong) == 2
    assert "expected a list" in capsys.readouterr().err


def test_a_label_with_no_name_exits_2(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(worktrees[0])
    broken = issue(5)
    broken["labels"] = [{"id": "LA_x"}]
    assert run(["next_issue.py"], listing([broken])) == 2


def test_listing_prints_free_issues_and_why_the_rest_are_not(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    code = run(["next_issue.py"], listing([issue(4), issue(5, labels=("future",))]))
    out, err = capsys.readouterr()
    assert code == 0
    assert out == "#4 Chore: issue 4\n"
    assert "#5 is not free: parked — labelled future" in err


def test_listing_with_nothing_free_exits_1(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    assert run(["next_issue.py"], listing([issue(5, children=1)])) == 1
    assert "nothing is free" in capsys.readouterr().err


def test_a_claim_is_visible_from_the_other_worktree(worktrees: tuple[Path, Path]) -> None:
    first, second = worktrees
    claim = Claims(first).take(5, "session-a", AT)
    assert claim is not None
    seen = Claims(second).held()[5]
    assert (seen.holder, seen.since) == ("session-a", "2026-10-26T12:00:00+00:00")


def test_a_second_create_fails_from_either_worktree(worktrees: tuple[Path, Path]) -> None:
    first, second = worktrees
    assert Claims(first).take(5, "session-a", AT) is not None
    assert Claims(second).take(5, "session-b", AT) is None
    assert Claims(first).take(5, "session-b", AT) is None
    assert Claims(first).held()[5].holder == "session-a"


def test_a_claim_lost_in_a_race_moves_on_to_the_next_candidate(
    worktrees: tuple[Path, Path],
) -> None:
    first, second = worktrees
    verdicts = judge(issues_from(round_trip([issue(4), issue(5), issue(6)])), {}, {}, OPERATOR)
    assert Claims(second).take(4, "session-b", AT) is not None
    claim, lost = claim_next(verdicts, Claims(first), "session-a", AT)
    assert claim is not None
    assert claim.number == 5
    assert lost == ["#4 was claimed first by session-b since 2026-10-26T12:00:00+00:00"]


def test_claim_skips_a_claimed_issue_and_prints_the_one_it_took(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first, second = worktrees
    monkeypatch.chdir(first)
    Claims(second).take(4, "session-b", AT)
    found = listing([issue(4), issue(5)])
    assert run(["next_issue.py", "--claim", "--by", "session-a"], found) == 0
    assert capsys.readouterr().out == "5\n"
    assert Claims(second).held()[5].holder == "session-a"


def test_claiming_a_named_issue_held_by_another_session_exits_1(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first, second = worktrees
    monkeypatch.chdir(first)
    Claims(second).take(5, "session-b", AT)
    code = run(["next_issue.py", "--claim", "5", "--by", "session-a"], listing([issue(5)]))
    assert code == 1
    assert "#5 is held by session-b" in capsys.readouterr().err


def test_claiming_a_named_issue_again_by_its_holder_succeeds(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    found = listing([issue(5)])
    assert run(["next_issue.py", "--claim", "5", "--by", "session-a"], found) == 0
    assert run(["next_issue.py", "--claim", "5", "--by", "session-a"], found) == 0
    assert capsys.readouterr().out == "5\n5\n"


def test_a_named_issue_that_is_not_free_is_claimed_with_a_note(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    found = listing([issue(5, blocked_by=((3, "OPEN"),))])
    assert run(["next_issue.py", "--claim", "5", "--by", "session-a"], found) == 0
    assert "which is not free: waits for #3" in capsys.readouterr().err


def test_claiming_an_issue_that_is_not_open_exits_1(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(worktrees[0])
    assert run(["next_issue.py", "--claim", "7", "--by", "session-a"], listing([issue(5)])) == 1
    assert 7 not in Claims(worktrees[0]).held()


def test_claim_without_a_session_is_refused(worktrees: tuple[Path, Path]) -> None:
    with pytest.raises(SystemExit) as raised:
        run(["next_issue.py", "--claim"], listing([issue(5)]))
    assert raised.value.code == 2


def test_a_session_name_with_a_space_is_refused() -> None:
    with pytest.raises(SystemExit) as raised:
        run(["next_issue.py", "--claim", "--by", "two words"], listing([issue(5)]))
    assert raised.value.code == 2


def test_release_drops_a_claim(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = worktrees
    monkeypatch.chdir(first)
    Claims(second).take(5, "session-b", AT)
    assert run(["next_issue.py", "--release", "5"], listing([issue(5)])) == 0
    assert 5 not in Claims(second).held()


def test_release_drops_a_claim_without_calling_github(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = worktrees
    monkeypatch.chdir(first)
    Claims(second).take(5, "session-b", AT)

    def offline(_: Path, kind: str) -> object:
        raise AuditError(f"gh {kind} list: could not connect")

    assert run(["next_issue.py", "--release", "5"], offline) == 0
    assert 5 not in Claims(second).held()


def test_every_run_releases_the_claims_of_issues_no_longer_open(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first, second = worktrees
    monkeypatch.chdir(first)
    Claims(second).take(3, "session-b", AT)
    Claims(second).take(5, "session-b", AT)
    assert run(["next_issue.py"], listing([issue(5)])) == 1
    assert set(Claims(second).held()) == {5}
    assert "released #3, no longer open" in capsys.readouterr().err


def test_a_ref_under_claims_that_is_not_a_number_is_ignored(worktrees: tuple[Path, Path]) -> None:
    first, _ = worktrees
    blob = subprocess.run(
        ["git", "hash-object", "-w", "--stdin"],
        cwd=first,
        input="someone\n",
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    git(first, "update-ref", f"{CLAIMS}notes", blob)
    assert Claims(first).held() == {}


def test_an_issue_by_another_account_is_the_operators_to_take() -> None:
    assert reasons_for([issue(5, author=STRANGER)])[5] == (
        "opened by stranger: the operator's to take",
    )


def test_an_issue_by_dependabot_is_free() -> None:
    assert reasons_for([issue(5, author=DEPENDABOT)])[5] == ()


def test_another_bot_is_not_trusted() -> None:
    renovate: dict[str, object] = {"is_bot": True, "login": "app/renovate"}
    assert reasons_for([issue(5, author=renovate)])[5] == (
        "opened by app/renovate: the operator's to take",
    )


def test_the_dependabot_login_without_the_bot_flag_is_not_trusted() -> None:
    impostor: dict[str, object] = {"is_bot": False, "login": "app/dependabot"}
    assert reasons_for([issue(5, author=impostor)])[5] == (
        "opened by app/dependabot: the operator's to take",
    )


def test_a_pull_request_by_another_account_holds_no_issue() -> None:
    assert reasons_for([issue(5)], [pull(9, "feat(#5): x", author=STRANGER)])[5] == ()


def test_a_pull_request_from_a_fork_holds_no_issue_even_the_operators() -> None:
    assert reasons_for([issue(5)], [pull(9, "feat(#5): x", forked=True)])[5] == ()


def test_a_dependabot_pull_request_holds_the_issue_it_names() -> None:
    found = reasons_for([issue(5)], [pull(9, "chore(#5): bump x", author=DEPENDABOT)])
    assert found[5] == ("pull request #9 is open",)


def test_a_pull_request_with_no_fork_flag_exits_2(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(worktrees[0])
    broken = pull(9, "feat(#5): x")
    del broken["isCrossRepository"]
    assert run(["next_issue.py"], listing([issue(5)], [broken])) == 2


def test_an_issue_with_no_author_exits_2(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    broken = issue(5)
    del broken["author"]
    assert run(["next_issue.py"], listing([broken])) == 2
    assert "#5.author is NoneType, expected an object" in capsys.readouterr().err


def test_listing_names_the_author_of_an_outside_issue(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    assert run(["next_issue.py"], listing([issue(4, author=STRANGER), issue(5)])) == 0
    out, err = capsys.readouterr()
    assert out == "#5 Chore: issue 5\n"
    assert "#4 is not free: opened by stranger: the operator's to take" in err


def test_claiming_the_next_issue_passes_over_an_outside_one(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    found = listing([issue(4, author=STRANGER), issue(5)])
    assert run(["next_issue.py", "--claim", "--by", "session-a"], found) == 0
    assert capsys.readouterr().out == "5\n"
    assert set(Claims(worktrees[0]).held()) == {5}


def test_claiming_a_named_outside_issue_is_refused(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])
    found = listing([issue(5, author=STRANGER)])
    assert run(["next_issue.py", "--claim", "5", "--by", "session-a"], found) == 1
    assert "#5 is not free: opened by stranger: the operator's to take" in (capsys.readouterr().err)
    assert Claims(worktrees[0]).held() == {}


def test_the_operator_is_read_once_per_run(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(worktrees[0])
    asked: list[Path] = []

    def operator(root: Path) -> str:
        asked.append(root)
        return OPERATOR

    found = listing([issue(4), issue(5)], [pull(9, "feat(#4): x")])
    assert main(["next_issue.py", "--claim", "--by", "session-a"], found, lambda: AT, operator) == 0
    assert asked == [worktrees[0]]


def test_release_reads_no_operator(
    worktrees: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = worktrees
    monkeypatch.chdir(first)
    Claims(second).take(5, "session-b", AT)

    def offline(_: Path) -> str:
        raise AuditError("gh api user: could not connect")

    assert main(["next_issue.py", "--release", "5"], listing([issue(5)]), lambda: AT, offline) == 0


def test_an_operator_lookup_that_fails_exits_2(
    worktrees: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(worktrees[0])

    def offline(_: Path) -> str:
        raise AuditError("gh api user: could not connect")

    assert main(["next_issue.py"], listing([issue(5)]), lambda: AT, offline) == 2
    assert "gh api user: could not connect" in capsys.readouterr().err
