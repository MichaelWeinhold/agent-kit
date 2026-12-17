from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Final

GH: Final = "gh"
PR_FIELDS: Final = "number,files"
FOLDERS: Final = ("docs/adr", "docs/agent-kit/adr")
ADR_NAME: Final = re.compile(r"^\d{4}-.+\.md$")
STATUS: Final = re.compile(r"^- \*\*Status:\*\* (\S.*?)\s*$", re.MULTILINE)
PROPOSED: Final = "Proposed"


class GateError(RuntimeError):
    pass


def mapping(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise GateError(f"{where} is {type(value).__name__}, expected an object")
    return {str(key): item for key, item in value.items()}


def sequence(value: object, where: str) -> list[object]:
    if not isinstance(value, list):
        raise GateError(f"{where} is {type(value).__name__}, expected a list")
    return list(value)


def text(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise GateError(f"{where} is {type(value).__name__}, expected a string")
    return value


def is_an_adr(path: str) -> bool:
    folder, _, name = path.rpartition("/")
    return folder in FOLDERS and ADR_NAME.match(name) is not None


def changed_paths(payload: object, number: int) -> list[str]:
    fields = mapping(payload, f"{GH} pr view")
    files = sequence(fields.get("files"), f"PR #{number}.files")
    return [text(mapping(item, "file").get("path"), f"PR #{number}.files.path") for item in files]


def status_of(path: Path) -> str | None:
    try:
        found = STATUS.search(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise GateError(f"could not read {path}: {error}") from error
    return None if found is None else found.group(1)


Reading = Callable[[list[str]], object]


def check(number: int, reading: Reading, root: Path) -> tuple[list[str], list[str]]:
    paths = changed_paths(reading(["pr", "view", str(number), "--json", PR_FIELDS]), number)
    adrs = [path for path in paths if is_an_adr(path) and (root / path).is_file()]
    proposed = [path for path in adrs if status_of(root / path) == PROPOSED]
    return adrs, proposed


def from_gh(arguments: list[str]) -> object:
    try:
        result = subprocess.run(
            [GH, *arguments], capture_output=True, text=True, timeout=60, check=False
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise GateError(f"{GH} could not run: {error}") from error
    if result.returncode != 0:
        raise GateError(result.stderr.strip() or f"{GH} exited {result.returncode}")
    try:
        payload: object = json.loads(result.stdout)
    except ValueError as error:
        raise GateError(f"{GH} returned output that is not JSON: {error}") from error
    return payload


def main(argv: list[str], reading: Reading = from_gh, root: Path | None = None) -> int:
    if len(argv) != 2 or not argv[1].isdigit():
        print(f"usage: {Path(argv[0]).name} <pr-number>", file=sys.stderr)
        return 2
    number = int(argv[1])
    try:
        adrs, proposed = check(number, reading, Path.cwd() if root is None else root)
    except GateError as error:
        print(error, file=sys.stderr)
        return 2
    print(f"PR #{number} adds or changes {len(adrs)} ADR(s), {len(proposed)} {PROPOSED}")
    for path in proposed:
        print(
            f"{path} reads Status: {PROPOSED}. The operator decides it in words, and the "
            "agent commits Accepted, Rejected or Parked by writing-an-adr. → kit ADR 0003, "
            "D8 and D10.",
            file=sys.stderr,
        )
    return 1 if proposed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
