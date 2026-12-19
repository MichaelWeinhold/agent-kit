from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import Final

from check_issue_umbrellas import ADR_FILE, ADRS

INDEX: Final = "README.md"
TEMPLATE: Final = "template.md"
EXEMPT: Final = frozenset({INDEX, TEMPLATE})
SLUG: Final = re.compile(r"^\d{4}-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
TITLE: Final = re.compile(r"^# (\d+)\. (\S.*?)\s*$")
FIELD: Final = re.compile(r"^- \*\*([^*]+):\*\* (\S.*?)\s*$")
FIELDS: Final = ("Status", "Date", "Issue")
REQUIRED: Final = ("Status", "Date")
VALUES: Final = {
    "Status": re.compile(r"^(?:Proposed|Accepted|Rejected|Parked)$"),
    "Date": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "Issue": re.compile(r"^#\d+$"),
}
STATEMENT: Final = re.compile(
    r"^In the context of .+? facing .+? we decided for .+? and against .+? "
    r"to achieve .+? accepting .+$"
)
PART: Final = re.compile(r"^## (.+?)\s*$")
DECISION: Final = re.compile(r"^### D(\d+) — \S")
SUBHEADING: Final = re.compile(r"^### ")
CONSEQUENCE: Final = re.compile(r"^- \*\*(Good|Bad):\*\* \S")
ALTERNATIVES_COLUMNS: Final = ("Option", "Why not", "Reopens if")
PARTS: Final = ("Context", "Decision", "Rejected alternatives", "Consequences", "Confirmation")
RESEARCH_PARTS: Final = (*PARTS, "Follow-ups", "Sources")
SOURCES: Final = "Sources"
CEILING: Final = 150
WIDTH: Final = 90
WRITE: Final = "uv run python scripts/check_adrs.py --write"
INDEX_HEAD: Final = (
    "# Architecture decision records\n"
    "\n"
    "This file is generated from the ADRs beside it. Change an ADR, then run\n"
    f"`{WRITE}`. → ADR 0003, D7.\n"
    "\n"
    "| ADR | Decision | Status |\n"
    "|---|---|---|\n"
)


@dataclass(frozen=True, slots=True)
class Field:
    line: int
    key: str
    value: str


@dataclass(frozen=True, slots=True)
class Part:
    name: str
    line: int
    body: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Record:
    name: str
    number: int
    title: str
    status: str
    length: int


def fences(lines: list[str]) -> list[bool]:
    flags: list[bool] = []
    fenced = False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
            flags.append(True)
        else:
            flags.append(fenced)
    return flags


def parts_of(lines: list[str]) -> list[Part]:
    found: list[Part] = []
    for index, (line, fenced) in enumerate(zip(lines, fences(lines), strict=True)):
        heading = None if fenced else PART.match(line)
        if heading is not None:
            found.append(Part(heading.group(1), index + 1))
        elif found:
            found[-1].body.append(line)
    return found


def above_sources(lines: list[str]) -> list[str]:
    for part in parts_of(lines):
        if part.name == SOURCES:
            return lines[: part.line - 1]
    return lines


def header(lines: list[str]) -> tuple[list[Field], list[int], int]:
    position = 1
    while position < len(lines) and not lines[position].strip():
        position += 1
    fields: list[Field] = []
    malformed: list[int] = []
    while position < len(lines) and lines[position].strip():
        match = FIELD.match(lines[position])
        if match is None:
            malformed.append(position + 1)
        else:
            fields.append(Field(position + 1, match.group(1), match.group(2)))
        position += 1
    return fields, malformed, position


def title_problems(name: str, number: int, lines: list[str]) -> list[str]:
    title = TITLE.match(lines[0]) if lines else None
    if title is None:
        return [f"{name}:1 must be '# {number}. <the decision as a statement>'. → ADR 0003, D1."]
    if int(title.group(1)) != number:
        return [
            f"{name}:1 is numbered {title.group(1)} and the file {number:04d}. "
            "Make the title's number the file's. → ADR 0003, D1."
        ]
    return []


def value_problem(name: str, entry: Field) -> str | None:
    if VALUES[entry.key].match(entry.value) is None:
        return (
            f"{name}:{entry.line} has {entry.key} {entry.value!r}, which is not of the form "
            f"{VALUES[entry.key].pattern}. → ADR 0003, D1 and D10."
        )
    if entry.key == "Date":
        try:
            date.fromisoformat(entry.value)
        except ValueError:
            return f"{name}:{entry.line} has Date {entry.value!r}, which is no calendar date."
    return None


def field_problems(name: str, fields: list[Field], malformed: list[int]) -> list[str]:
    found = [
        f"{name}:{line} sits in the header and is not '- **Key:** value' on one line. "
        "→ ADR 0003, D1."
        for line in malformed
    ]
    known = [entry for entry in fields if entry.key in FIELDS]
    found += [
        f"{name}:{entry.line} has the header field {entry.key!r}; the fields are "
        f"{', '.join(FIELDS)}. → ADR 0003, D1."
        for entry in fields
        if entry.key not in FIELDS
    ]
    keys = [entry.key for entry in known]
    found += [
        f"{name} has no {key} in its header. → ADR 0003, D1." for key in REQUIRED if key not in keys
    ]
    found += [
        f"{name} has {key} {keys.count(key)} times in its header; it takes one. → ADR 0003, D1."
        for key in FIELDS
        if keys.count(key) > 1
    ]
    ranks = [FIELDS.index(key) for key in keys]
    if ranks != sorted(ranks):
        found.append(
            f"{name} has its header fields in the order {', '.join(keys)}; the order is "
            f"{', '.join(FIELDS)}. → ADR 0003, D1."
        )
    found += [problem for entry in known if (problem := value_problem(name, entry)) is not None]
    return found


def statement_problems(name: str, lines: list[str], end: int) -> list[str]:
    position = end
    while position < len(lines) and not lines[position].strip():
        position += 1
    start = position
    paragraph: list[str] = []
    while position < len(lines) and lines[position].strip():
        paragraph.append(lines[position].strip())
        position += 1
    while position < len(lines) and not lines[position].strip():
        position += 1
    if not paragraph or PART.match(paragraph[0]) is not None:
        return [f"{name} has no Y-statement after its header. → ADR 0003, D1."]
    found: list[str] = []
    if STATEMENT.match(" ".join(paragraph)) is None:
        found.append(
            f"{name}:{start + 1} opens a paragraph that is not a Y-statement: 'In the context of "
            "… facing … we decided for … and against … to achieve … accepting …'. "
            "→ ADR 0003, D1."
        )
    if position < len(lines) and PART.match(lines[position]) is None:
        found.append(
            f"{name}:{position + 1} is a second paragraph before '## Context'; the Y-statement "
            "is one paragraph. → ADR 0003, D1."
        )
    return found


def part_problems(name: str, parts: list[Part], research: bool) -> list[str]:
    names = tuple(part.name for part in parts)
    expected = RESEARCH_PARTS if research else PARTS
    if names != expected:
        kind = "with an Issue: header" if research else "without an Issue: header"
        return [
            f"{name} has the parts {', '.join(names) or 'none'}. An ADR {kind} has "
            f"{', '.join(expected)}, in that order; Follow-ups and Sources belong to an ADR "
            "that answers a research issue. → ADR 0003, D1."
        ]
    return [
        f"{name}:{part.line} opens an empty part, {part.name}. → ADR 0003, D1."
        for part in parts
        if not any(line.strip() for line in part.body)
    ]


def decision_problems(name: str, part: Part) -> list[str]:
    headings = [
        (part.line + offset + 1, line)
        for offset, line in enumerate(part.body)
        if SUBHEADING.match(line) is not None
    ]
    found = [
        f"{name}:{line} is not '### D<n> — <one direct, positive sentence>'. → ADR 0003, D1, D3."
        for line, text in headings
        if DECISION.match(text) is None
    ]
    numbers = [int(match.group(1)) for _, text in headings if (match := DECISION.match(text))]
    if not headings:
        found.append(f"{name} has no '### D1 — …' under Decision. → ADR 0003, D1.")
    elif not found and any(later <= earlier for earlier, later in pairwise(numbers)):
        found.append(
            f"{name} numbers its decisions {', '.join(f'D{n}' for n in numbers)}; each takes "
            "a new number, higher than the one before. → ADR 0003, D2 and D4."
        )
    return found


def alternatives_problems(name: str, part: Part) -> list[str]:
    filled = [line.strip() for line in part.body if line.strip()]
    rows = [line for line in filled if line.startswith("|")]
    columns = [cell.strip() for cell in filled[0].strip("|").split("|")] if filled else []
    named = tuple(column for column in columns if column in ALTERNATIVES_COLUMNS)
    if columns[:1] != ["Option"] or named != ALTERNATIVES_COLUMNS or len(rows) < 3:
        return [
            f"{name}:{part.line} holds no table with the columns "
            f"{', '.join(ALTERNATIVES_COLUMNS)}, in that order, and a row per option. "
            "→ ADR 0003, D1."
        ]
    return []


def consequence_problems(name: str, part: Part) -> list[str]:
    bullets = [
        (part.line + offset + 1, line)
        for offset, line in enumerate(part.body)
        if line.startswith("- ")
    ]
    found = [
        f"{name}:{line} is a consequence that is neither '- **Good:**' nor '- **Bad:**'. "
        "→ ADR 0003, D1."
        for line, text in bullets
        if CONSEQUENCE.match(text) is None
    ]
    kinds = {match.group(1) for _, text in bullets if (match := CONSEQUENCE.match(text))}
    found += [
        f"{name} has no '- **{kind}:**' consequence. → ADR 0003, D1."
        for kind in ("Good", "Bad")
        if kind not in kinds
    ]
    return found


def content_problems(name: str, parts: list[Part]) -> list[str]:
    checks = {
        "Decision": decision_problems,
        "Rejected alternatives": alternatives_problems,
        "Consequences": consequence_problems,
    }
    return [
        problem
        for part in parts
        if part.name in checks
        for problem in checks[part.name](name, part)
    ]


def size_problems(name: str, lines: list[str]) -> list[str]:
    above = above_sources(lines)
    found: list[str] = []
    if len(above) > CEILING:
        found.append(
            f"{name} is {len(above)} lines above '## Sources' and the ceiling is {CEILING}. "
            "A record that needs more holds more than one question; split it. → ADR 0003, D6."
        )
    found += [
        f"{name}:{number} is {len(line)} characters of prose and the limit is {WIDTH}. "
        "Rewrap it; headings, tables, fenced code and Sources are exempt. → ADR 0003, D6."
        for number, (line, fenced) in enumerate(zip(above, fences(above), strict=True), 1)
        if not fenced and not line.lstrip().startswith(("|", "#")) and len(line) > WIDTH
    ]
    return found


def shape_problems(name: str, number: int, text: str) -> list[str]:
    lines = text.splitlines()
    fields, malformed, end = header(lines)
    parts = parts_of(lines)
    research = any(entry.key == "Issue" for entry in fields)
    return (
        title_problems(name, number, lines)
        + field_problems(name, fields, malformed)
        + statement_problems(name, lines, end)
        + part_problems(name, parts, research)
        + content_problems(name, parts)
        + size_problems(name, lines)
    )


def record_of(name: str, number: int, text: str) -> Record:
    lines = text.splitlines()
    title = TITLE.match(lines[0]) if lines else None
    fields, _, _ = header(lines)
    status = next((entry.value for entry in fields if entry.key == "Status"), "")
    return Record(
        name=name,
        number=number,
        title=title.group(2) if title else "",
        status=status,
        length=len(above_sources(lines)),
    )


def cell(value: str) -> str:
    return value.replace("|", "\\|")


def index_text(records: list[Record]) -> str:
    rows = "".join(
        f"| [{record.number:04d}]({record.name}) | {cell(record.title)} | {cell(record.status)} |\n"
        for record in records
    )
    return INDEX_HEAD + rows


def adr_files(root: Path) -> list[Path]:
    directory = root / ADRS
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.glob("*.md") if path.name not in EXEMPT)


def read(root: Path) -> tuple[list[Record], list[str]]:
    records: list[Record] = []
    found: list[str] = []
    for path in adr_files(root):
        name = (ADRS / path.name).as_posix()
        match = ADR_FILE.match(path.name)
        if match is None or SLUG.match(path.name) is None:
            found.append(
                f"{name} is not named NNNN-<slug>.md, four digits and a lower-case slug. "
                "→ ADR 0003, D1."
            )
            continue
        text = path.read_text(encoding="utf-8")
        number = int(match.group(1))
        found += shape_problems(name, number, text)
        records.append(record_of(path.name, number, text))
    records.sort(key=lambda record: (record.number, record.name))
    numbers = [record.number for record in records]
    found += [
        f"{ADRS.as_posix()} has {numbers.count(number)} ADRs numbered {number:04d}; "
        "each number is taken once. → ADR 0003, D1."
        for number in sorted(set(numbers))
        if numbers.count(number) > 1
    ]
    return records, found


def index_problems(root: Path, records: list[Record]) -> list[str]:
    path = root / ADRS / INDEX
    current = path.read_text(encoding="utf-8") if path.is_file() else None
    if current is None and not records:
        return []
    if current != index_text(records):
        state = "missing" if current is None else "not what --write generates from the ADRs"
        return [f"{(ADRS / INDEX).as_posix()} is {state}. Run `{WRITE}`. → ADR 0003, D7."]
    return []


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="check_adrs.py")
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--write", action="store_true")
    arguments = parser.parse_args(argv[1:])
    root: Path = arguments.root.resolve()
    try:
        records, found = read(root)
        if arguments.write and records:
            (root / ADRS / INDEX).write_text(index_text(records), encoding="utf-8")
        found += index_problems(root, records)
    except (OSError, UnicodeDecodeError) as error:
        print(f"could not read the ADRs: {error}", file=sys.stderr)
        return 2
    for record in records:
        print(f"{ADRS.as_posix()}/{record.name}: {record.length} of {CEILING} lines")
    for problem in found:
        print(problem, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
