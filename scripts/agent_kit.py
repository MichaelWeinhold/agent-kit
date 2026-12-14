from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

GIT: Final = "git"
MANIFEST: Final = "agent-kit.toml"
LOCK: Final = "agent-kit.lock"
ITSELF: Final = PurePosixPath("scripts/agent_kit.py")
KIT_ROOT: Final = Path(__file__).resolve().parents[1]
COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")
DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
RESERVED: Final = frozenset({MANIFEST, LOCK, ".git"})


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
class Lock:
    tag: str
    commit: str
    files: dict[PurePosixPath, str]
    directories: tuple[PurePosixPath, ...]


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


def tracked(root: Path, path: PurePosixPath, *flags: str) -> list[PurePosixPath]:
    listed = git(root, "ls-files", "-z", *flags, "--", str(path))
    return sorted(PurePosixPath(name) for name in listed.split("\0") if name)


def payload(kit: Path) -> Payload:
    files: list[Shipped] = []
    directories: list[PurePosixPath] = []
    for entry in manifest(kit):
        found = tracked(kit, entry.source)
        if not found:
            raise ProblemError(f"{MANIFEST} ships {entry.source}, which git does not track")
        if found == [entry.source]:
            files.append(entry)
            continue
        directories.append(entry.destination)
        files.extend(
            Shipped(name, entry.destination / name.relative_to(entry.source)) for name in found
        )
    seen: set[PurePosixPath] = set()
    for shipped in files:
        if shipped.destination in seen:
            raise ProblemError(f"{MANIFEST} lands two files on {shipped.destination}")
        seen.add(shipped.destination)
    return Payload(tuple(files), tuple(directories))


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def lock_text(lock: Lock) -> str:
    directories = ", ".join(quoted(str(path)) for path in lock.directories)
    lines = [
        f"tag = {quoted(lock.tag)}",
        f"commit = {quoted(lock.commit)}",
        f"directories = [{directories}]",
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
    return Lock(
        tag,
        commit,
        hashes,
        tuple(relative(path, f"{LOCK} directory") for path in directories),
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


def sync(kit: Path, target: Path, untagged: bool) -> str:
    kit = repository_root(kit)
    target = repository_root(target)
    if target == kit:
        raise CannotRunError("the kit cannot sync into itself")
    tag, commit = version(kit, untagged)
    shipped = payload(kit)
    contents = {entry.destination: (kit / entry.source).read_bytes() for entry in shipped.files}
    destinations = {path: inside(target, path) for path in contents}
    previous = read_lock(target).files if (target / LOCK).exists() else {}
    stale = [inside(target, path) for path in previous if path not in contents]
    for located in stale:
        if located.is_file():
            located.unlink()
            prune(target, located)
    for path, content in contents.items():
        destination = destinations[path]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    lock = Lock(
        tag,
        commit,
        {path: digest(content) for path, content in contents.items()},
        shipped.directories,
    )
    (target / LOCK).write_text(lock_text(lock), encoding="utf-8")
    label = tag or "an untagged commit"
    return f"synced {len(contents)} files at {label} ({commit[:12]}), removed {len(stale)}"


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


def check(root: Path) -> tuple[str, list[str]]:
    root = repository_root(root)
    if (root / LOCK).exists():
        lock = read_lock(root)
        found = lock_problems(root, lock)
        label = lock.tag or "an untagged commit"
        return f"agent-kit {label} ({lock.commit[:12]}): {len(lock.files)} files locked", found
    if (root / MANIFEST).exists():
        shipped = payload(root)
        return f"{MANIFEST} ships {len(shipped.files)} files", []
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
