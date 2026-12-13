# 1. How this repository is worked

- **Status:** Proposed
- **Date:** 2026-12-13

In the context of a workflow kit whose code agents write and one person steers, facing
agents that rebuild a procedure from memory and repositories that inherit every rule, we
decided for short markdown instruction files, one path from issue to squash merge held by
a commit guard and a ruleset, one list of checks run locally and in CI, and the operator's
look at every green pull request, and against a required approval and a release branch, to
achieve rules that hold whether or not an agent has read them, accepting an issue, a
branch, a green pipeline and the operator's word for every change.

## Context

- **The kit is worked by its own workflow**, taken from the most developed of the
  repositories that already run it (issue 2).
- **An agent reconstructs a procedure from memory unless it is told where the procedure
  is**, so a rule that matters is held by a mechanism as well as written down.
- **Every repository that takes the kit inherits what is decided here**, so a rule is
  argued once, in writing, and fits any product (`AGENTS.md`, architecture rule 1).
- **How other repositories take the kit** is issue 1's question.

## Decision

### D1 — Instruction files are markdown, short, and each thing has one home

`AGENTS.md` holds invariants and commands, for any agent. `CLAUDE.md` imports it with
`@AGENTS.md` and adds what is specific to Claude Code. Rationale goes in `README.md`,
decisions in `docs/adr/`, procedures in skills, a rule for one directory in a path-scoped
rule. Each thing is written in full once, and every other mention is a pointer.

`scripts/check_instructions.py` holds the sizes: 200 lines per always-on file and 270 for
the pair, 500 per skill and 200 per rule, 1000 for everything loaded on demand. Prose
wraps at 90 characters, so a line ceiling measures content rather than line length.

### D2 — Every change goes issue → branch → PR → green → squash merge

Each change has its own issue, groomed before a branch is cut: the original request
verbatim, the scope as found, and a *Done when* that can be checked. An issue title, a
branch and a commit take a Conventional Commits type: `feat: …`, `feat/…`, and a commit of
one line, `feat(#n): …`, with the issue number as the scope, authored by the human alone.
`.claude/hooks/git_commit_guard.py` holds this whether or not it was read.

A `bug` fix starts with a test that fails for the bug's reason, committed with the fix.

### D3 — The local checks and the CI job are one list

The `## Tooling` block in `AGENTS.md` and the `check` job in `checks.yml` are compared for
equality, so the checks a session runs before a push are the checks the pipeline confirms.
Gates that read the pull request itself — its closing references and its new packages —
run in their own workflows, which re-run when the description is edited.

`pr-closes.yml` grants `issues: read`. Without it, GitHub's GraphQL API returns an empty
list of closing references instead of an error, and the gate would pass everything.

### D4 — A research issue ends in an ADR, and its follow-ups are its children

Implementation starts once its ADR is accepted. Each change the ADR recommends is a
sub-issue of the research issue, which carries ☂️ and closes with its last child.
`scripts/check_issue_umbrellas.py` reports orphans and parents owed a close.

### D6 — `main` is the one branch, and a release is a tag

`main` takes squash or rebase merges, under a ruleset that binds everyone. Nothing here is
deployed: a repository that takes the kit pins a tag or a commit of `main`, so a tag, cut
by hand, is the release.

### D7 — A package comes in when it is worth it

The scripts use the standard library only (`AGENTS.md`, architecture rule 2), so a package
enters as a development tool. The pull request that adds one carries a
`## Dependency: <name>` section answering six questions: what it replaces, who publishes
it, whether it is maintained, its licence, what it pulls in, and where it runs. A version
bump goes in as it is. `pr-dependencies.yml` enforces the section.

### D8 — Hand-made state is written down as state, with its history beside it

Whatever is done by hand outside the repository is reproducible from `docs/manual-steps/`:
the commands, one check each, and the undo. What a run printed goes to a history file
beside it. `docs/MANUAL_STEPS.md` indexes them within 100 lines, and each file stays
within 250. `check_instructions.py` holds the ceilings whether or not the directory
exists, since a repository that takes the kit may have one.

### D9 — The client's settings are checked, not trusted

`.claude/settings.json` turns off the client's own git instructions and every attribution
key, and sets `autoCompactWindow` to 200000. Two attribution keys are strings and one is a
boolean, and the client discards a value of the wrong type silently, so
`check_instructions.py` asserts each value and its type. A session ends after a merge with
`/clear`, so the next issue starts inside that window.

### D10 — Every session works in its own worktree and holds its own issue

A session works each issue in a `git worktree` of its own, cut from `origin/main`, and
never in the shared checkout, which stays on `main`. Git refuses to check out a branch
another worktree holds, so no session can switch the branch under another or commit to
it. A session claims its issue with `scripts/next_issue.py`, which creates the claim as a
ref under `refs/claims/` in the local repository, shared by all its worktrees, and only
when that ref is absent, so each issue has one holder.

### D11 — The operator merges a green pull request, unless they waived the look

A session hands a green pull request to the operator and merges it only on their word. A
session merges on green by itself only when the operator said beforehand that they will
not look at it. The look is a step of the workflow, not a ruleset approval.

## Rejected alternatives

| Option | For | Why not | Reopens if |
|---|---|---|---|
| XML-structured or YAML rule files | D1 | clients read them as text; markdown with frontmatter is what every agent client ships | a client defines a structured format it enforces |
| A required approval in the ruleset | D2, D11 | with one maintainer, a required approval is self-approval | a second person has push access |
| Merge on green by itself, always | D11 | a change reaches `main` that the operator never saw | never; the operator waives the look per change |
| Look for another session, and share the checkout while none is there | D10 | the look is a moment: a session arriving after it switches the branch under the first, and a commit lands on the wrong branch | the client isolates each session's working tree by itself |
| A `production` branch, as repositories that run a host or a device keep | D6 | there is nothing to promote; a tag pins exactly the commit a consumer needs | the kit grows something that runs somewhere on its own |

D3, D4, D7, D8 and D9 weighed no alternative: they record the process the repository
started with.

## Consequences

- **Good:** a rule that matters holds by a hook, a ruleset or a check, whether or not an
  agent has read it.
- **Good:** a repository that takes the kit inherits rules that were argued once, in
  writing.
- **Good:** the operator sees every change before it reaches `main`, unless they waived it.
- **Bad:** every change, a typo included, costs an issue, a branch and a green pipeline.
- **Bad:** a green pull request waits for the operator; a session cannot finish alone.
- **Bad:** a session on another machine or in the cloud sees no claim; D10 holds for
  sessions on one machine.
- **Bad:** the size ceilings force a split before a file feels full.
- **Bad:** every issue pays for a worktree: its own `uv sync`, and a directory under
  `.claude/worktrees/` until the merge removes it.

## Confirmation

- D1, D8, D9: `scripts/check_instructions.py`.
- D2: `.claude/hooks/git_commit_guard.py` and the branch ruleset.
- D3: `scripts/check_instructions.py`, which compares the two lists and the gates'
  permissions.
- D4: `scripts/check_issue_umbrellas.py`.
- D6: the branch ruleset, as `AGENTS.md`, *How work happens here*, describes it.
- D7: `pr-dependencies.yml`.
- D10: `scripts/next_issue.py`, and `feature-lifecycle`, step 2.
- D11: `feature-lifecycle`, steps 6 and 7; `AGENTS.md`, *How work happens here*.
