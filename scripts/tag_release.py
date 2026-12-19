from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

GIT: Final = "git"
PATTERN: Final = "v*"
VERSION: Final = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
SUBJECT: Final = re.compile(r"^(?P<type>[a-z]+)(?:\([^)]*\))?(?P<breaking>!)?: ")


class TagError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True, order=True)
class Version:
    major: int
    minor: int
    patch: int

    def __str__(self) -> str:
        return f"v{self.major}.{self.minor}.{self.patch}"

    @classmethod
    def parse(cls, tag: str) -> Version | None:
        match = VERSION.match(tag)
        if match is None:
            return None
        major, minor, patch = (int(part) for part in match.groups())
        return cls(major, minor, patch)

    def after(self, subjects: Sequence[str]) -> Version:
        matches = [SUBJECT.match(subject) for subject in subjects]
        breaking = any(match is not None and match["breaking"] for match in matches)
        feature = any(match is not None and match["type"] == "feat" for match in matches)
        if self.major == 0:
            if breaking:
                return Version(0, self.minor + 1, 0)
            return Version(0, self.minor, self.patch + 1)
        if breaking:
            return Version(self.major + 1, 0, 0)
        if feature:
            return Version(self.major, self.minor + 1, 0)
        return Version(self.major, self.minor, self.patch + 1)


def git(root: Path, *arguments: str) -> str:
    try:
        completed = subprocess.run(
            [GIT, *arguments], cwd=root, capture_output=True, text=True, check=False
        )
    except OSError as error:
        raise TagError(f"{GIT} could not run: {error}") from error
    if completed.returncode != 0:
        raise TagError(f"{GIT} {' '.join(arguments)} failed: {completed.stderr.strip()}")
    return completed.stdout


def lines(output: str) -> list[str]:
    return [line for line in output.splitlines() if line.strip()]


def newest(tags: Sequence[str]) -> tuple[str, Version] | None:
    versions = [(tag, version) for tag in tags if (version := Version.parse(tag)) is not None]
    return max(versions, key=lambda pair: pair[1]) if versions else None


def annotation(version: Version, subjects: Sequence[str]) -> str:
    return "\n".join([str(version), "", *(f"- {subject}" for subject in subjects)])


def release(root: Path, remote: str | None) -> str:
    on_head = newest(lines(git(root, "tag", "--list", PATTERN, "--points-at", "HEAD")))
    if on_head is not None:
        return f"HEAD is already tagged {on_head[0]}"
    last = newest(lines(git(root, "tag", "--list", PATTERN, "--merged", "HEAD")))
    if last is None:
        raise TagError(f"no {PATTERN} tag of the form vX.Y.Z is reachable from HEAD")
    tag, version = last
    subjects = list(reversed(lines(git(root, "log", "--no-merges", "--format=%s", f"{tag}..HEAD"))))
    if not subjects:
        return f"no commit since {tag} but merge commits, nothing to tag"
    following = version.after(subjects)
    git(root, "tag", "--annotate", str(following), "--message", annotation(following, subjects))
    if remote is not None:
        git(root, "push", remote, f"refs/tags/{following}")
    return f"tagged {following} after {tag}: {len(subjects)} commits"


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=Path(argv[0]).name,
        description="Tag HEAD with the next version, read from the commits since the last tag.",
    )
    parser.add_argument("--push", metavar="REMOTE", help="push the new tag to this remote")
    arguments = parser.parse_args(argv[1:])
    try:
        print(release(Path.cwd(), arguments.push))
    except TagError as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
