@AGENTS.md
@docs/agent-kit/CLAUDE.md

# agent-kit

What is true of this repository alone. The two files above are the ones it ships.
→ ADR 0002, D4.

## What this is

The shared agent workflow — instruction-file rules, skills, the commit guard, the guard
scripts and the PR gates — worked in this repository by that same workflow, and taken by
other repositories as a pinned copy. → README; issue 1 for the plan.

**Change a shipped file here only**; `agent-kit.toml` lists them.

**Read `.claude/skills/rolling-out-a-release/SKILL.md` before offering a tag** to the
repositories that take the kit. The kit alone has that skill.

## Architecture rules

The numbers are stable: cite them, and keep them consecutive when one is added.

1. **Name no repository that takes the kit, its product, its host or its owner's
   details.** This repository is public; a shared file is written for any repository.
2. **Write every script in Python 3.12's standard library, with no runtime package.** A
   repository that takes the kit needs only `uv` and Python to run it.
3. **Shell out only to `git`, `gh` and `uv`**, each named once in a module constant.
   → ADR 0012.
4. **Keep a script's exit codes to `0` clean, `1` problems found, `2` could not run**,
   and print problems to stderr.

## Tooling

Python 3.12 and `uv` — never pip or poetry. `ruff` for lint and format, `mypy`
strict, `pytest`.

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy scripts tests .claude/hooks
uv run pytest
uv run python scripts/check_instructions.py
uv run python scripts/agent_kit.py check
uv run python scripts/check_adrs.py
```

## Code style

- **Write raw code.** No inline comments, no docstrings, no block comments.
- **Type strictly, with no half measures.** `mypy` runs `strict` and
  `warn_unreachable`.
- **Type every value in our own code concretely, never as `Any`** — ruff's `ANN401`
  makes it an error.
- **Take `gh` and `git` output in as `object`** and narrow it with `isinstance`; a
  payload of the wrong shape exits `2`, never a guess.

## Changing a skill

`.claude/settings.json` enables the `skill-creator` plugin. **Change a skill only with its
evals run, the version on `main` as the baseline**, and put both pass rates in the PR.

- The cases are `.claude/skills/<name>/evals/<case>/`, in the layout
  `claude plugin eval` reads; run them by `skill-creator`, or by
  `claude plugin eval . --allow-tools Write` from the skill directory.
- A case's prompt runs no command and asks for the plan in `answer.md`, since a run in
  this repository reaches GitHub.
- **Grant `Write` to every run**; without it no case writes `answer.md`, and every grader
  fails.
