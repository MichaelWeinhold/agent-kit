# agent-kit

One agent workflow, kept in one place: the instruction-file rules, the skills that walk a
change from issue to merge, the commit guard, the guard scripts and the pull-request gates.
Each repository that uses it takes a **pinned, checked copy**, so an improvement lands once
and reaches every repository as a reviewed pull request, and a copy edited in place is
caught instead of drifting.

**Status:** bootstrapping. This repository is worked by its own workflow; how other
repositories take it is being decided in [issue 1](../../issues/1).

## What is in it

| Path | What it is |
|---|---|
| `AGENTS.md`, `docs/agent-kit/CLAUDE.md` | the shipped rules for any agent, and the Claude Code specifics |
| `CLAUDE.md` | imports both, then this repository's own facts, architecture rules and checks |
| `.claude/skills/` | `feature-lifecycle`, `grooming-an-issue`, `picking-the-next-issue` |
| `.claude/rules/` | how instruction text is written; the pipeline; the tests |
| `.claude/hooks/git_commit_guard.py` | refuses a commit on `main`, on a stray branch, with a body or with an AI trailer |
| `agent-kit.toml`, `scripts/agent_kit.py` | what a taking repository receives; `sync` writes it at a tag with a lock, `check` fails on drift |
| `scripts/check_instructions.py` | sizes, widths, frontmatter, settings, and the local-checks / CI parity |
| `scripts/check_pr_closes.py` | a PR closes only its own issue, and never a research issue |
| `scripts/check_dependencies.py` | a PR that adds a package explains it |
| `scripts/check_pr_adrs.py` | no ADR a PR adds or changes reads `Proposed` |
| `scripts/check_adrs.py` | each ADR's shape and size, and the index `docs/adr/README.md` it writes |
| `scripts/check_issue_umbrellas.py` | research issues, their children, and ☂️ |
| `scripts/next_issue.py` | parallel sessions claim issues without colliding |
| `.github/workflows/` | `checks.yml` and its entry points; five reusable workflows, the four PR gates and the parent closer, each with its `kit-` caller |

## Why it is shaped this way

**The rules live in the clone.** Any agent reads markdown files it finds in the
repository; a rule that only one client loads from somewhere else is a rule the other
agents never see. That is also why a copy has to be *checked*: a copy is what every tool
can read, and a check is what keeps it from drifting.

**What must hold is a mechanism, not a sentence.** The commit guard, the rulesets and the
PR gates hold whether or not an instruction was read. Instruction text says what to do;
the mechanisms make the important parts impossible to skip.

**Decisions are written down with what would reopen them.** `docs/adr/` records each
decision, the alternatives it rejected, and the condition under which each one should be
looked at again.

## Taking the kit

`agent-kit.toml` names every shipped file and where it lands. From a clean checkout of a
tag here, write them into a repository's clone, then open a pull request there:

```bash
uv run python scripts/agent_kit.py sync ../other-repository
```

That writes `agent-kit.lock`: the tag, its commit and each file's SHA-256. In the taking
repository, `uv run python scripts/agent_kit.py check` fails on a shipped file that was
edited, removed or added to, with no network. A fix to a shipped file is made here and
synced back. → ADR 0002.

The workflow callers `agent-kit.toml` lists are written rather than copied: each
`uses: ./.github/workflows/<name>.yml` becomes a call of this repository's workflow at the
locked commit. `sync` also adds this repository to the `ignore` of the taking repository's
`github-actions` Dependabot entry, so only `sync` moves that pin; `check` fails on a caller
pinned elsewhere or on a missing ignore. → ADR 0013, D2 and D3.

## Development

```bash
uv sync
uv run pytest
```

The full list of checks is the `## Tooling` block in `CLAUDE.md`, and CI runs exactly that
list.

## Licence

MIT — see `LICENSE`.
