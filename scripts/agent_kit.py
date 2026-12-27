from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from kit_settings import PROJECT, TABLE, SettingsError, settings

GIT: Final = "git"
MANIFEST: Final = "agent-kit.toml"
LOCK: Final = "agent-kit.lock"
ITSELF: Final = PurePosixPath("scripts/agent_kit.py")
KIT_ROOT: Final = Path(__file__).resolve().parents[1]
COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")
DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
RESERVED: Final = frozenset({MANIFEST, LOCK, ".git"})
WORKFLOWS: Final = PurePosixPath(".github/workflows")
DEPENDABOT: Final = PurePosixPath(".github/dependabot.yml")
OWNER_NAME: Final = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
LOCAL_USES: Final = re.compile(r"^(\s*uses:\s*)\./(\S+?)[ \t]*$", re.MULTILINE)
ECOSYSTEM: Final = re.compile(
    r"""^(\s*)(-\s+)?package-ecosystem:\s*["']?github-actions["']?\s*(?:#.*)?$"""
)
IGNORE_KEY: Final = re.compile(r"^(\s*)ignore:\s*$")
MODULES: Final = PurePosixPath("modules")
MODULE_NAME: Final = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MODULE_KEYS: Final = frozenset({"description", "ship"})
MODULE_SKILLS: Final = PurePosixPath(".claude/skills")
MODULE_RULES: Final = PurePosixPath(".claude/rules")
MODULE_SCRIPTS: Final = PurePosixPath("scripts")


class CannotRunError(Exception):
    pass


class ProblemError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Shipped:
    source: PurePosixPath
    destination: PurePosixPath


@dataclass(frozen=True, slots=True)
class Payload:
    files: tuple[Shipped, ...]
    directories: tuple[PurePosixPath, ...]


@dataclass(frozen=True, slots=True)
class Module:
    name: str
    description: str
    entries: tuple[Shipped, ...]


@dataclass(frozen=True, slots=True)
class Calls:
    repository: str
    callers: tuple[PurePosixPath, ...]


@dataclass(frozen=True, slots=True)
class Lock:
    tag: str
    commit: str
    files: dict[PurePosixPath, str]
    directories: tuple[PurePosixPath, ...]
    calls: Calls = Calls("", ())
    modules: tuple[str, ...] = ()


def git(root: Path, *arguments: str) -> str:
    try:
        result = subprocess.run(
            [GIT, *arguments],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise CannotRunError(f"{GIT} could not run: {error}") from error
    if result.returncode != 0:
        raise CannotRunError(
            f"{GIT} {' '.join(arguments)} failed in {root}: {result.stderr.strip()}"
        )
    return result.stdout


def relative(value: object, where: str) -> PurePosixPath:
    if not isinstance(value, str) or not value:
        raise ProblemError(f"{where} is {value!r}, expected a relative path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or "\\" in value
        or ".." in path.parts
        or str(path) != value
        or path.parts[0] in RESERVED
    ):
        raise ProblemError(f"{where} {value!r} is not a path inside the repository")
    return path


def toml(path: Path) -> dict[str, object]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProblemError(f"{path.name} cannot be read: {error}") from error


def manifest(kit: Path) -> list[Shipped]:
    ship = toml(kit / MANIFEST).get("ship")
    if not isinstance(ship, dict) or not ship:
        raise ProblemError(f"{MANIFEST} has no [ship] table of source = destination")
    entries = [
        Shipped(relative(source, f"{MANIFEST} source"), relative(target, f"{MANIFEST} {source}"))
        for source, target in ship.items()
    ]
    if not any(entry.source == ITSELF == entry.destination for entry in entries):
        raise ProblemError(f"{MANIFEST} must ship {ITSELF} to {ITSELF}")
    return entries


def calls_from(loaded: dict[str, object], where: str) -> Calls:
    callers = loaded.get("callers", [])
    if not isinstance(callers, list):
        raise ProblemError(f"{where} callers is {callers!r}, expected a list of paths")
    paths = tuple(relative(caller, f"{where} caller") for caller in callers)
    for path in paths:
        if path.parent != WORKFLOWS:
            raise ProblemError(f"{where} caller {path} is not in {WORKFLOWS}")
    repository = loaded.get("repository", "")
    if not isinstance(repository, str) or (paths and OWNER_NAME.match(repository) is None):
        raise ProblemError(f"{where} repository is {repository!r}, expected owner/name")
    return Calls(repository, paths)


def pinned(text: str, caller: PurePosixPath, calls: Calls, commit: str, tag: str) -> str:
    comment = f" # {tag}" if tag else ""
    replaced, count = LOCAL_USES.subn(
        lambda match: f"{match.group(1)}{calls.repository}/{match.group(2)}@{commit}{comment}",
        text,
    )
    if count == 0:
        raise ProblemError(f"{caller} has no 'uses: ./<workflow>' line for sync to pin")
    return replaced


def indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def actions_entries(lines: list[str]) -> list[tuple[int, int, int]]:
    found: list[tuple[int, int, int]] = []
    for number, line in enumerate(lines):
        match = ECOSYSTEM.match(line)
        if match is None:
            continue
        key = len(match.group(1)) + len(match.group(2) or "")
        start = number
        while not lines[start].lstrip().startswith("-"):
            start -= 1
            if start < 0 or (lines[start].strip() and indent(lines[start]) < key - 2):
                raise ProblemError(f"{DEPENDABOT} line {number + 1} is in no list entry")
        end = start + 1
        while end < len(lines) and (not lines[end].strip() or indent(lines[end]) > key - 2):
            end += 1
        found.append((start, end, key))
    return found


def ignores(lines: list[str], pattern: str) -> bool:
    entry = re.compile(rf"""^\s*-?\s*dependency-name:\s*["']?{re.escape(pattern)}["']?\s*$""")
    return any(entry.match(line) for line in lines)


def with_ignore(text: str, repository: str) -> str:
    pattern = f"{repository}*"
    lines = text.splitlines()
    for start, end, key in reversed(actions_entries(lines)):
        if ignores(lines[start:end], pattern):
            continue
        below = next(
            (
                number
                for number in range(start, end)
                if (match := IGNORE_KEY.match(lines[number])) and len(match.group(1)) == key
            ),
            None,
        )
        if below is None:
            lines[start + 1 : start + 1] = [
                f"{' ' * key}ignore:",
                f'{" " * (key + 2)}- dependency-name: "{pattern}"',
            ]
            continue
        following = lines[below + 1] if below + 1 < end else ""
        column = indent(following) if following.lstrip().startswith("-") else key + 2
        lines.insert(below + 1, f'{" " * column}- dependency-name: "{pattern}"')
    return "\n".join(lines) + ("\n" if text.endswith("\n") or not text else "")


def tracked(root: Path, path: PurePosixPath, *flags: str) -> list[PurePosixPath]:
    listed = git(root, "ls-files", "-z", *flags, "--", str(path))
    return sorted(PurePosixPath(name) for name in listed.split("\0") if name)


def files_of(kit: Path, entry: Shipped) -> list[Shipped]:
    found = tracked(kit, entry.source)
    if found == [entry.source]:
        return [entry]
    return [Shipped(name, entry.destination / name.relative_to(entry.source)) for name in found]


def payload(kit: Path, enabled: Iterable[Shipped] = ()) -> Payload:
    files: list[Shipped] = []
    directories: list[PurePosixPath] = []
    for entry in [*manifest(kit), *enabled]:
        found = files_of(kit, entry)
        if not found:
            raise ProblemError(f"{MANIFEST} ships {entry.source}, which git does not track")
        if found != [entry]:
            directories.append(entry.destination)
        files.extend(found)
    seen: set[PurePosixPath] = set()
    for shipped in files:
        if shipped.destination in seen:
            raise ProblemError(f"{MANIFEST} lands two files on {shipped.destination}")
        seen.add(shipped.destination)
    return Payload(tuple(files), tuple(directories))


def module_table(name: str, table: object) -> Module:
    where = f"{MANIFEST} [modules.{name}]"
    if MODULE_NAME.match(name) is None:
        raise ProblemError(f"{where} is not a module name; use lowercase words joined by '-'")
    if not isinstance(table, dict):
        raise ProblemError(f"{where} is {table!r}, expected a table")
    if unknown := sorted(set(table) - MODULE_KEYS):
        raise ProblemError(f"{where} has {', '.join(unknown)}; it takes description and ship")
    description = table.get("description")
    if not isinstance(description, str) or not description.strip() or "\n" in description:
        raise ProblemError(f"{where} description is {description!r}, expected one line")
    ship = table.get("ship")
    if not isinstance(ship, dict) or not ship:
        raise ProblemError(f"{where} has no [modules.{name}.ship] table of source = destination")
    entries = tuple(
        Shipped(relative(source, f"{where} source"), relative(target, f"{where} {source}"))
        for source, target in ship.items()
    )
    return Module(name, description, entries)


def modules(kit: Path) -> list[Module]:
    declared = toml(kit / MANIFEST).get("modules", {})
    if not isinstance(declared, dict):
        raise ProblemError(f"{MANIFEST} modules is {declared!r}, expected [modules.<name>] tables")
    return [module_table(name, table) for name, table in declared.items()]


def chosen_modules(root: Path) -> tuple[str, ...]:
    try:
        return settings(root).modules
    except SettingsError as error:
        raise ProblemError(str(error)) from error


def enabled_entries(kit: Path, chosen: tuple[str, ...], label: str) -> list[Shipped]:
    declared = {module.name: module for module in modules(kit)}
    unknown = [name for name in chosen if name not in declared]
    if unknown:
        offered = ", ".join(sorted(declared)) or "none"
        raise ProblemError(
            f"{TABLE} modules in {PROJECT} names {', '.join(unknown)}, which the kit at {label} "
            f"does not have; its modules are: {offered}"
        )
    return [entry for name in chosen for entry in declared[name].entries]


def module_files(kit: Path) -> list[Shipped]:
    return [
        shipped
        for module in modules(kit)
        for entry in module.entries
        for shipped in files_of(kit, entry)
    ]


def under(path: PurePosixPath, roots: Iterable[PurePosixPath]) -> bool:
    return any(path.is_relative_to(root) for root in roots)


def module_may_land(destination: PurePosixPath) -> bool:
    if destination.is_relative_to(MODULE_SKILLS):
        return len(destination.relative_to(MODULE_SKILLS).parts) > 1
    if destination.is_relative_to(MODULE_RULES):
        return destination.suffix == ".md"
    return destination.is_relative_to(MODULE_SCRIPTS)


def placement_problems(kit: Path, module: Module) -> list[str]:
    home = MODULES / module.name
    found: list[str] = []
    for entry in module.entries:
        if entry.source == home or not entry.source.is_relative_to(home):
            found.append(
                f"module {module.name} ships {entry.source}, outside {home}/, where its "
                "files live. → kit ADR 0022, D7."
            )
        elif not tracked(kit, entry.source):
            found.append(f"module {module.name} ships {entry.source}, which git does not track")
    return found


def landing_problems(kit: Path, declared: list[Module]) -> list[str]:
    core = payload(kit)
    owned = [shipped.destination for shipped in core.files] + list(core.directories)
    landed: dict[PurePosixPath, str] = {}
    found: list[str] = []
    for module in declared:
        for shipped in (file for entry in module.entries for file in files_of(kit, entry)):
            lands = f"module {module.name} lands {shipped.source} on {shipped.destination}"
            if not module_may_land(shipped.destination):
                found.append(
                    f"{lands}. A module lands only in {MODULE_SKILLS}/<skill>/, as a .md in "
                    f"{MODULE_RULES}/, or in {MODULE_SCRIPTS}/; anything else would overwrite "
                    "a repository's own file or need a hand edit there. → kit ADR 0022, D6."
                )
            elif under(shipped.destination, owned):
                found.append(
                    f"{lands}, which the core ships. A module adds to the core and never "
                    "replaces a core file. → kit ADR 0022, D1."
                )
            elif (other := landed.setdefault(shipped.destination, module.name)) != module.name:
                found.append(f"{lands}, where module {other} lands too")
    return found


def module_problems(kit: Path) -> list[str]:
    declared = modules(kit)
    placed = [problem for module in declared for problem in placement_problems(kit, module)]
    found = placed or landing_problems(kit, declared)
    names = {module.name for module in declared}
    homes = {path.parts[1] for path in tracked(kit, MODULES) if len(path.parts) > 2}
    return found + [
        f"{MODULES}/{name}/ has no [modules.{name}] table in {MANIFEST}, so nothing ships it"
        for name in sorted(homes - names)
    ]


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def lock_text(lock: Lock) -> str:
    directories = ", ".join(quoted(str(path)) for path in lock.directories)
    callers = ", ".join(quoted(str(path)) for path in lock.calls.callers)
    enabled = ", ".join(quoted(name) for name in lock.modules)
    lines = [
        f"tag = {quoted(lock.tag)}",
        f"commit = {quoted(lock.commit)}",
        f"directories = [{directories}]",
        f"repository = {quoted(lock.calls.repository)}",
        f"callers = [{callers}]",
        f"modules = [{enabled}]",
        "",
        "[files]",
        *(f"{quoted(str(path))} = {quoted(hashed)}" for path, hashed in lock.files.items()),
    ]
    return "\n".join(lines) + "\n"


def read_lock(root: Path) -> Lock:
    loaded = toml(root / LOCK)
    tag, commit = loaded.get("tag"), loaded.get("commit")
    if not isinstance(tag, str):
        raise ProblemError(f"{LOCK} tag is {tag!r}, expected a string")
    if not isinstance(commit, str) or COMMIT.match(commit) is None:
        raise ProblemError(f"{LOCK} commit is {commit!r}, expected a full commit SHA")
    directories = loaded.get("directories", [])
    if not isinstance(directories, list):
        raise ProblemError(f"{LOCK} directories is {directories!r}, expected a list")
    files = loaded.get("files")
    if not isinstance(files, dict):
        raise ProblemError(f"{LOCK} has no [files] table")
    hashes: dict[PurePosixPath, str] = {}
    for name, hashed in files.items():
        if not isinstance(hashed, str) or DIGEST.match(hashed) is None:
            raise ProblemError(f"{LOCK} {name} is {hashed!r}, expected a SHA-256")
        hashes[relative(name, f"{LOCK} file")] = hashed
    enabled = loaded.get("modules", [])
    if not isinstance(enabled, list) or not all(
        isinstance(name, str) and MODULE_NAME.match(name) for name in enabled
    ):
        raise ProblemError(f"{LOCK} modules is {enabled!r}, expected a list of module names")
    return Lock(
        tag,
        commit,
        hashes,
        tuple(relative(path, f"{LOCK} directory") for path in directories),
        calls_from(loaded, LOCK),
        tuple(str(name) for name in enabled),
    )


def inside(root: Path, path: PurePosixPath) -> Path:
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ProblemError(f"{path} resolves to {resolved}, outside {root}")
    return resolved


def repository_root(path: Path) -> Path:
    top = Path(git(path, "rev-parse", "--show-toplevel").strip()).resolve()
    if top != path.resolve():
        raise CannotRunError(f"{path} is not the root of a git repository; its root is {top}")
    return top


def version(kit: Path, untagged: bool) -> tuple[str, str]:
    if git(kit, "status", "--porcelain", "--untracked-files=no").strip():
        raise CannotRunError(f"{kit} has uncommitted changes; sync from a clean checkout of a tag")
    commit = git(kit, "rev-parse", "HEAD").strip()
    try:
        tag = git(kit, "describe", "--exact-match", "--tags", "HEAD").strip()
    except CannotRunError as error:
        if not untagged:
            raise CannotRunError(
                f"{kit} is not at a tag; check out a tag, or pass --untagged"
            ) from error
        tag = ""
    return tag, commit


def prune(root: Path, path: Path) -> None:
    for parent in path.parents:
        if parent == root or not parent.is_relative_to(root) or any(parent.iterdir()):
            return
        parent.rmdir()


def collisions(
    contents: dict[PurePosixPath, bytes],
    destinations: dict[PurePosixPath, Path],
    before: Lock | None,
) -> list[PurePosixPath]:
    listed = set() if before is None else {*before.files, *before.calls.callers}
    return [
        path
        for path, content in contents.items()
        if path not in listed
        and destinations[path].exists()
        and not (destinations[path].is_file() and destinations[path].read_bytes() == content)
    ]


def sync(kit: Path, target: Path, untagged: bool) -> str:
    kit = repository_root(kit)
    target = repository_root(target)
    if target == kit:
        raise CannotRunError("the kit cannot sync into itself")
    tag, commit = version(kit, untagged)
    chosen = chosen_modules(target)
    shipped = payload(kit, enabled_entries(kit, chosen, tag or commit[:12]))
    calls = calls_from(toml(kit / MANIFEST), MANIFEST)
    contents = {entry.destination: (kit / entry.source).read_bytes() for entry in shipped.files}
    for caller in calls.callers:
        if caller in contents:
            raise ProblemError(f"{MANIFEST} both ships and calls {caller}")
        text = (kit / caller).read_text(encoding="utf-8")
        contents[caller] = pinned(text, caller, calls, commit, tag).encode()
    destinations = {path: inside(target, path) for path in contents}
    before = read_lock(target) if (target / LOCK).exists() else None
    if refused := collisions(contents, destinations, before):
        raise ProblemError(
            "\n".join(
                f"sync would overwrite {path}, which {LOCK} does not list as the kit's"
                for path in refused
            )
            + "\nNothing was written. Move each file aside or delete it, then sync again."
        )
    previous = [] if before is None else [*before.files, *before.calls.callers]
    stale = [inside(target, path) for path in previous if path not in contents]
    for located in stale:
        if located.is_file():
            located.unlink()
            prune(target, located)
    for path, content in contents.items():
        destination = destinations[path]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    dependabot = inside(target, DEPENDABOT)
    if calls.callers and dependabot.is_file():
        current = dependabot.read_text(encoding="utf-8")
        if (updated := with_ignore(current, calls.repository)) != current:
            dependabot.write_text(updated, encoding="utf-8")
    lock = Lock(
        tag,
        commit,
        {path: digest(content) for path, content in contents.items() if path not in calls.callers},
        shipped.directories,
        calls,
        tuple(sorted(chosen)),
    )
    (target / LOCK).write_text(lock_text(lock), encoding="utf-8")
    label = tag or "an untagged commit"
    enabled = ", ".join(lock.modules) or "none"
    return (
        f"synced {len(contents)} files at {label} ({commit[:12]}), removed {len(stale)}, "
        f"modules: {enabled}"
    )


def module_list_problems(root: Path, lock: Lock) -> list[str]:
    chosen = chosen_modules(root)
    if set(chosen) == set(lock.modules):
        return []
    listed = ", ".join(chosen) or "none"
    locked = ", ".join(lock.modules) or "none"
    at = lock.tag or f"{lock.commit}, with --untagged"
    return [
        f"{TABLE} modules in {PROJECT} lists {listed}, and {LOCK} has {locked}. Run "
        f"`uv run python scripts/agent_kit.py sync <this repository>` from a clean kit clone at "
        f"{at}, which writes the modules the list names. → kit ADR 0022, D5."
    ]


def lock_problems(root: Path, lock: Lock) -> list[str]:
    found: list[str] = []
    for path, hashed in lock.files.items():
        located = inside(root, path)
        if not located.is_file():
            found.append(f"{path} is missing; run sync, never restore it by hand")
        elif digest(located.read_bytes()) != hashed:
            found.append(f"{path} is edited; make the change in the kit and sync it back")
    for directory in lock.directories:
        for path in tracked(root, directory, "--cached", "--others", "--exclude-standard"):
            if path not in lock.files and (root / path).is_file():
                found.append(f"{path} is unlisted in {directory}, which the kit owns")
    return found


def workflow_files(root: Path) -> list[Path]:
    directory = root / WORKFLOWS
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.iterdir() if path.suffix in {".yml", ".yaml"})


def caller_problems(root: Path, lock: Lock) -> list[str]:
    if not lock.calls.callers:
        return []
    uses = re.compile(rf"^\s*uses:\s*{re.escape(lock.calls.repository)}/(\S+?)@(\S+)", re.MULTILINE)
    found: list[str] = []
    for caller in lock.calls.callers:
        located = inside(root, caller)
        if not located.is_file():
            found.append(f"{caller} is missing; run sync, never restore it by hand")
        elif uses.search(located.read_text(encoding="utf-8")) is None:
            found.append(f"{caller} calls no workflow of {lock.calls.repository}; run sync")
    for path in workflow_files(root):
        found += [
            f"{path.relative_to(root).as_posix()} calls {workflow} at {ref}, and {LOCK} is at "
            f"{lock.commit}. Move both with sync. → kit ADR 0013, D2."
            for workflow, ref in uses.findall(path.read_text(encoding="utf-8"))
            if ref != lock.commit
        ]
    return found


def dependabot_problems(root: Path, lock: Lock) -> list[str]:
    path = inside(root, DEPENDABOT)
    if not lock.calls.callers or not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    pattern = f"{lock.calls.repository}*"
    return [
        f"{DEPENDABOT} line {start + 1} lets Dependabot move the kit's pin, which only sync "
        f'moves; run sync, which ignores "{pattern}" there. → kit ADR 0013, D3.'
        for start, end, _key in actions_entries(lines)
        if not ignores(lines[start:end], pattern)
    ]


def kit_caller_problems(root: Path) -> list[str]:
    calls = calls_from(toml(root / MANIFEST), MANIFEST)
    found: list[str] = []
    for caller in calls.callers:
        if not tracked(root, caller):
            found.append(f"{MANIFEST} calls {caller}, which git does not track")
            continue
        text = (root / caller).read_text(encoding="utf-8")
        workflows = [PurePosixPath(match.group(2)) for match in LOCAL_USES.finditer(text)]
        if not workflows:
            found.append(f"{caller} has no 'uses: ./<workflow>' line for sync to pin")
        found += [
            f"{caller} calls {workflow}, which git does not track"
            for workflow in workflows
            if not tracked(root, workflow)
        ]
    return found


def check(root: Path) -> tuple[str, list[str]]:
    root = repository_root(root)
    if (root / LOCK).exists():
        lock = read_lock(root)
        found = (
            module_list_problems(root, lock)
            + lock_problems(root, lock)
            + caller_problems(root, lock)
            + dependabot_problems(root, lock)
        )
        label = lock.tag or "an untagged commit"
        summary = (
            f"agent-kit {label} ({lock.commit[:12]}): {len(lock.files)} files locked, "
            f"{len(lock.calls.callers)} callers pinned, {len(lock.modules)} modules"
        )
        return summary, found
    if (root / MANIFEST).exists():
        shipped = payload(root)
        callers = calls_from(toml(root / MANIFEST), MANIFEST).callers
        summary = (
            f"{MANIFEST} ships {len(shipped.files)} files, {len(callers)} callers "
            f"and {len(modules(root))} modules"
        )
        return summary, kit_caller_problems(root) + module_problems(root)
    raise CannotRunError(f"{root} has neither {LOCK} nor {MANIFEST}")


def parser() -> argparse.ArgumentParser:
    parsing = argparse.ArgumentParser(prog="agent_kit.py")
    commands = parsing.add_subparsers(dest="command", required=True)
    syncing = commands.add_parser("sync", help="write the shared files and the lock")
    syncing.add_argument("target", type=Path)
    syncing.add_argument("--kit", type=Path, default=KIT_ROOT)
    syncing.add_argument("--untagged", action="store_true")
    checking = commands.add_parser("check", help="fail on an edited, missing or unlisted file")
    checking.add_argument("root", type=Path, nargs="?", default=Path.cwd())
    return parsing


def main(argv: list[str]) -> int:
    arguments = parser().parse_args(argv[1:])
    try:
        if arguments.command == "sync":
            print(sync(arguments.kit, arguments.target, arguments.untagged))
            return 0
        summary, found = check(arguments.root)
    except CannotRunError as error:
        print(error, file=sys.stderr)
        return 2
    except ProblemError as error:
        print(error, file=sys.stderr)
        return 1
    print(summary)
    for problem in found:
        print(problem, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
