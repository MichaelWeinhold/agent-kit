# agent-kit

[![Main](https://github.com/MichaelWeinhold/agent-kit/actions/workflows/main.yml/badge.svg?branch=main)](https://github.com/MichaelWeinhold/agent-kit/actions/workflows/main.yml)
[![Latest tag](https://img.shields.io/github/v/tag/MichaelWeinhold/agent-kit?sort=semver&label=release)](https://github.com/MichaelWeinhold/agent-kit/releases)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Licence: MIT](https://img.shields.io/github/license/MichaelWeinhold/agent-kit)](LICENSE)

**Coding agents work best inside rules they cannot skip.** agent-kit is one such rule set,
kept in one place: the instruction files, the skills that take a change from issue to
merge, the hooks that guard every commit, and the gates that hold a pull request until it
is right. Each repository that uses it takes a **pinned, checked copy**, so an improvement
lands once and reaches every repository as a reviewed pull request, and a copy edited in
place is caught instead of drifting.

**Status:** in use. A release is a tag the pipeline cuts on `production`; the badge above
names the latest.

## How a change flows

```mermaid
flowchart LR
    issue[Issue<br/>groomed and claimed] --> tree[Own worktree<br/>and branch]
    tree --> checks[Local checks<br/>green]
    checks --> commit[Guarded<br/>one-line commit]
    commit --> pr[Pull request]
    pr --> gates{CI checks<br/>and PR gates}
    gates -- red --> tree
    gates -- green --> merge[Squash merge<br/>on main]
    merge --> prod[Promoted to<br/>production]
    prod --> tag[Tag cut<br/>by the pipeline]
    tag --> sync[Synced into each<br/>taking repository]
```

Each step is held twice: by a skill the agent reads before acting, and by a mechanism —
a hook, a gate or the pipeline — that holds whether or not it did.

## Quick start

Take the kit into a repository from a clean checkout of the latest tag:

```bash
git clone --branch <latest tag> https://github.com/MichaelWeinhold/agent-kit.git
cd agent-kit && uv sync
uv run python scripts/agent_kit.py sync ../your-repository
```

Then open a pull request in `your-repository`. There, `uv run python scripts/agent_kit.py
check` fails on any shipped file that was edited, removed or added to, with no network.
→ ADR 0002.

## What is in it

| Path | What it is |
|---|---|
| `AGENTS.md`, `docs/agent-kit/CLAUDE.md` | the shipped rules for any agent, and the Claude Code specifics |
| `CLAUDE.md` | imports both, then this repository's own facts, architecture rules and checks |
| `.claude/skills/` | `feature-lifecycle`, `grooming-an-issue`, `picking-the-next-issue`, `writing-an-adr`, `rolling-out-a-release` |
| `.claude/rules/` | how instruction text is written; the pipeline; the tests |
| `.claude/hooks/` | the commit guard, the edit guard, the pre-push checks and the Python formatter |
| `agent-kit.toml`, `scripts/agent_kit.py` | what a taking repository receives; `sync` writes it at a tag with a lock, `check` fails on drift, and `modules`, `enable` and `disable` list and switch a module at the locked commit |
| `scripts/` | the checks behind every gate, issue claiming and release tagging, each in the standard library |
| `.github/workflows/` | `checks.yml` and its entry points, `production.yml`, and the four reusable gates with their `kit-` callers |
| `docs/adr/` | every decision, what it rejected, and what would reopen it |
| `docs/manual-steps/` | the state made by hand outside the repository, and how to make it again |

<details><summary>The hooks, scripts and workflows one by one</summary>

| Path | What it does |
|---|---|
| `.claude/hooks/git_commit_guard.py` | refuses a commit on `main`, on a stray branch, with a body or with an AI trailer |
| `.claude/hooks/edit_guard.py` | refuses an edit on a branch the commit guard would refuse |
| `.claude/hooks/pre_push_checks.py` | refuses a push until the local checks pass |
| `.claude/hooks/format_python.py` | formats a Python file after each edit |
| `scripts/run_checks.py` | runs the `## Tooling` block in `CLAUDE.md`, the same list CI runs |
| `scripts/check_instructions.py` | sizes, widths, bold rules that open with a prohibition, frontmatter, settings, and the local-checks / CI parity |
| `scripts/check_adrs.py` | each ADR's shape and size, and the index `docs/adr/README.md` it writes |
| `scripts/check_pr_closes.py` | a PR closes only its own issue, and never a research issue |
| `scripts/check_pr_bug_test.py` | a PR that closes a bug changes a test |
| `scripts/check_dependencies.py` | a PR that adds a package explains it |
| `scripts/check_issue_umbrellas.py` | research issues, their children, and ☂️ |
| `scripts/merge_gate.py` | gates a pull request on a clean worktree of its head and posts `local / merge-gate` |
| `scripts/close_finished_parent.py` | closes a parent issue once its last sub-issue closes |
| `scripts/next_issue.py` | parallel sessions claim issues without colliding |
| `scripts/tag_release.py` | reads the next version from the commits and tags `production` |
| `.github/workflows/pr.yml`, `main.yml` | the checks on every pull request and every push to `main` |
| `.github/workflows/production.yml` | the checks on `production`, then the release tag and its GitHub Release |
| `.github/workflows/pr-*.yml`, `close-finished-parent.yml` | the reusable gates, each called by its `kit-` caller |

</details>

## How this repository is worked

The kit is built by coding agents under the rules it ships, so every rule here has been
used on the kit itself before any other repository takes it.

- **Every change starts as an issue** in the shape `grooming-an-issue` gives it.
- **Every issue is worked by one agent session**, in its own worktree, by
  `feature-lifecycle`.
- **Every pull request passes the same gates** a taking repository gets;
  [pull request 110](../../pull/110) is a typical one.
- **Every decision is an ADR** in [`docs/adr/`](docs/adr/README.md), with the
  alternatives it rejected.
- **The operator decides**: an ADR, a merge and a release each wait for their word.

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

## Taking the kit, in detail

`agent-kit.toml` names every shipped file and where it lands. `sync` writes them into a
repository's clone and writes `agent-kit.lock`: the tag, its commit and each file's
SHA-256. A fix to a shipped file is made here and synced back. → ADR 0002.

The workflow callers `agent-kit.toml` lists are written rather than copied: each
`uses: ./.github/workflows/<name>.yml` becomes a call of this repository's workflow at the
locked commit. `sync` also adds this repository to the `ignore` of the taking repository's
`github-actions` Dependabot entry, so only `sync` moves that pin; `check` fails on a caller
pinned elsewhere or on a missing ignore. → ADR 0013, D2 and D3.

A new release reaches each taking repository as one issue and one pull request, offered by
the `rolling-out-a-release` skill. → ADR 0015.

## Development

```bash
uv sync
uv run pytest
uv run python scripts/run_checks.py .
```

The full list of checks is the `## Tooling` block in `CLAUDE.md`, and CI runs exactly that
list. How to contribute is in [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Licence

MIT — see [`LICENSE`](LICENSE).
