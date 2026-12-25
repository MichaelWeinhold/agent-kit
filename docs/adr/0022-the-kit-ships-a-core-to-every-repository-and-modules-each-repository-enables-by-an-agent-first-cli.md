# 22. The kit ships a core to every repository, and modules each repository enables by an agent-first CLI

- **Status:** Accepted
- **Date:** 2026-12-25
- **Issue:** #135

In the context of a young kit that will soon hold stack-specific material — UI design,
backend basics, Firebase skills — facing a payload that every taking repository takes
whole, so that one stack's skill would load in every session of every repository, we
decided for a core that every repository takes and named modules that each repository
enables or disables with `scripts/agent_kit.py`, a CLI built for an agent first, with the
choice committed in `[tool.agent-kit]` and recorded in the lock, and against one payload
for all, a per-machine choice, an opt-out list, a second kit per stack and an interactive
picker, to achieve a repository that loads only what its stack needs and changes that
from any clone with one command, accepting module files the kit itself never runs, about
150 lines of new code in `agent_kit.py`, and a change to kit ADR 0002, D1.

## Context

- **The operator expects modules soon**: UI design in general, backend basics, Firebase
  skills, written in a taking repository first and then worth sharing (issue 135,
  *Original request*, 2026-12-25).
- **No taking repository would leave out a file shipped today.** All four take every
  caller, hook, skill and rule; read from their clones and `agent-kit.lock` on
  2026-12-24. Everything shipped today is the core.
- **A skill's name and description load at startup, and a path-scoped rule only when a
  matching file is read** (`docs/agent-kit/CLAUDE.md`, *What Claude Code loads on its
  own*). A stack's skill shipped to every repository costs context in each.
- **`check_instructions.py` fails a path-scoped rule any of whose globs matches no
  file**, in `glob_problems`. A stack's rule cannot ship to a repository without the
  stack.
- **ADR 0021 ships the local merge gate to every repository and switches it on by
  `[tool.agent-kit] main-gate`**, since it needs a caller filter and a ruleset status:
  a setting over core files, not a module.
- **`sync` reads the kit's manifest and the target's lock**, and nothing of the target's
  `[tool.agent-kit]`; read in `scripts/agent_kit.py` on 2026-12-24.
- **Every taking repository has a `pyproject.toml` with `[tool.agent-kit]`**, the Rust
  one included; read in their clones on 2026-12-24.
- **GitHub serves a shallow fetch of one commit by its SHA**: `git fetch --depth 1
  <url> <sha>` into an empty repository, then `git show <sha>:agent-kit.toml`, worked on
  2026-12-25.
- **The operator wants the choice made per repository, from whichever machine the
  project is open on**, and the CLI used mostly by an agent (issue 135, *Original
  request*, 2026-12-25).

## Decision

### D1 — The kit ships a core to every repository, and modules a repository enables

The core is everything `[ship]` in `agent-kit.toml` lists today: `AGENTS.md`, the guards,
the gates, the scripts and the lifecycle skills. A module is a named set of files that
reaches only a repository that enables it. A module adds to the core and never replaces a
core file, so every repository keeps the guards and gates the kit relies on.

### D2 — A repository's modules are `[tool.agent-kit] modules`, committed with it

The list in `pyproject.toml` is the choice, and `agent-kit.lock` records the modules and
the files it wrote. Any clone on any machine reads the same choice and changes it with
one command; the change lands as a pull request like any other, and CI's `check` sees it.

### D3 — `agent_kit.py` lists, enables and disables a module at the locked commit

`modules` lists each module of the locked kit commit and whether it is on; `enable
<name>` and `disable <name>` edit the list, write or remove the module's files and
rewrite the lock. They read the kit at the commit the lock names, fetched by `git` into
the repository's own object store, so turning a module on never moves the kit's version
and writes nothing outside the clone. `sync` writes the core and the enabled modules at
a new tag, so a release keeps each repository's choice.

### D4 — The CLI is built for an agent first

It never prompts; every command takes its choice as arguments. `--json` prints one JSON
document on stdout; exit codes are `0` clean, `1` problems found, `2` could not run; each
problem names the command that fixes it. `enable` of an enabled module and `disable` of
a disabled one exit `0` and change nothing. `modules` marks a module *suggested* when a
file its manifest names exists, such as `firebase.json`. An agent enables or disables a
module on the operator's word and proposes a suggested one; `AGENTS.md` states this.

### D5 — `check` fails when the lock and the module list disagree

A module's files are locked and hashed like the core's. A list edited by hand, or a
module's file edited, missing or unlisted, fails with the command that repairs it.

### D6 — A module holds skills, rules, reference material and scripts

A module holds no hook, no caller and no required check. Each of those needs a hand edit
in a taking repository — its `.claude/settings.json` or its branch ruleset — which a
module enabled by one command must never leave behind. A module's path-scoped rule globs
by file extension, so it matches in any repository of its stack; a rule tied to one
repository's layout stays with that repository.

### D7 — In the kit, a module lives in `modules/<name>/`, and the kit checks its shape

`agent-kit.toml` gives each module a `[modules.<name>]` table: a one-line description,
the files that mark it suggested, and its `source = destination` entries. The kit loads
none of them: its own `.claude/` holds only the core. `check_instructions.py` holds a
module's skills and rules to the same length, frontmatter and wording rules as the
core's, and `agent_kit.py check` fails on a module whose source git does not track.

## Rejected alternatives

| Option | Why not | Reopens if |
|---|---|---|
| One payload for all, a stack's file shaped to do nothing elsewhere | a stack's skill loads its description in every repository, and a stack's rule fails the dead-glob check where its stack is absent | the kit holds no module a year after this ADR is accepted |
| A per-machine choice in an untracked file | CI, a fresh clone and the release's `sync` cannot see it, so the copy is no longer the one the lock pins | the operator needs two machines to hold different modules in one repository |
| An opt-out list, `[tool.agent-kit] exclude` | a repository could drop a guard or gate the kit relies on | never; the core is not optional |
| A second kit per stack, with its own manifest, lock and release | a second tag, sync and release pull request per release, for a handful of files | a module gains a release cadence or an owner of its own |
| An interactive picker, as `firebase init` has | an agent cannot answer a prompt, and arguments serve a person as well | the operator asks for a picker on top of the arguments |
| A module that carries a hook, a caller or a required check | each needs a hand edit in every repository that enables it | `sync` writes `.claude/settings.json` and the ruleset requires one aggregate check |
| The kit enabling every module for itself | the kit would load Firebase and UI skills it has no use for | the kit itself gains a module's stack |
| Fetching the kit into a temporary clone outside the repository | kit ADR 0002, D5 keeps the kit's writes inside the clone, and the object store serves as well | never |

## Consequences

- **Good:** a repository loads only the skills and rules its stack needs.
- **Good:** a module written in one repository reaches the others by one `enable`, at a
  pinned commit, and is bumped once by the release.
- **Good:** an agent can list, suggest and switch modules with no prompt to get past.
- **Bad:** the kit never runs a module's files itself; a module is first exercised in a
  taking repository.
- **Bad:** about 150 lines and their tests join `agent_kit.py` and `kit_settings.py`,
  shipped to every repository.
- **Bad:** kit ADR 0002, D1 no longer holds whole: a module is shared without running
  here.
- **Bad:** `enable` needs the network the first time a commit is read.

## Confirmation

- D1, D3, D5: `scripts/agent_kit.py` and `tests/test_agent_kit.py`.
- D2: `scripts/kit_settings.py` and `tests/test_kit_settings.py`.
- D4: the tests of `agent_kit.py`'s output and exit codes, and `AGENTS.md`, *Shipped
  files*.
- D6, D7: `agent_kit.py check` in the kit, which refuses a module that ships a hook or a
  caller, and `check_instructions.py` over `modules/`.

## Follow-ups

Filed as sub-issues of issue 135 once this ADR is accepted:

1. `agent-kit.toml` gains `[modules.<name>]` tables, and the kit's checks cover
   `modules/` (D6, D7).
2. `[tool.agent-kit] modules`, the lock's module list, and `sync` and `check` reading
   them (D2, D3, D5).
3. `agent_kit.py modules`, `enable` and `disable`, agent-first, with `--json` (D3, D4).
4. `AGENTS.md` names the CLI and when an agent runs it (D4).
5. Kit ADR 0002, D1 changed by `writing-an-adr`, on the operator's word (D1, D7).

Issue 136, which waits for this one, then weighs the UI guides as the first module.

## Sources

Read on 2026-12-24 and 2026-12-25.

- `scripts/agent_kit.py`, `scripts/kit_settings.py`, `scripts/check_instructions.py` and
  `.claude/hooks/format_python.py`, at `origin/main` 841a530.
- The four taking repositories' `agent-kit.lock`, `pyproject.toml`,
  `.claude/settings.json`, `.claude/rules/` and `.github/workflows/`, in their local
  clones.
- Git, [git-fetch](https://git-scm.com/docs/git-fetch), fetching a commit by its SHA,
  tried against this repository on 2026-12-25.
