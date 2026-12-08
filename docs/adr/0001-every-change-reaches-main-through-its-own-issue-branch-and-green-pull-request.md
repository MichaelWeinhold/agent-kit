# 1. Every change reaches `main` through its own issue, branch and green pull request

- **Status:** Proposed
- **Date:** 2026-12-08

In the context of a workflow kit whose code agents write and one person steers, facing
agents that rebuild a procedure from memory and changes that land without a request behind
them, we decided for one path per change — a groomed issue, a dedicated branch for that
issue, one-line commits by the human, a pull request that closes only its own issue, a
green pipeline and a squash merge, held by the commit guard and the ruleset — and against
a human review gate and pushes to `main`, to achieve a history in which every change
traces to a request and passed the same checks, accepting an issue, a branch and a
pipeline run for every change, a typo included.

## Context

- **The kit is worked by its own workflow**, taken from the most developed of the
  repositories that already ran it (issue 2).
- **One person steers, and agents write most of the code** (issue 5, *Scope, as found*).
- **An agent rebuilds a procedure from memory unless it is sent to the file that holds
  it**, as the ADR 0001 taken over from the base stated (issue 2).
- **GitHub closes an issue on a keyword anywhere in a pull request's body**, whatever the
  sentence means, and its GraphQL API returns an empty list of closing references, with no
  error, to a token without `issues: read` (`pr-closes.yml`).
- **The ruleset `main` is active with no bypass actor**: it requires a pull request and
  four green checks, and refuses deletion and force pushes (read with `gh api` on
  2026-12-08).

## Decision

### D1 — Every change starts as a groomed issue

Its body holds the original request verbatim, the scope as investigation found it, and a
*Done when* that can be checked, and a branch is cut once it reads correctly. The request
stays traceable, and an agent starts from what was asked rather than what it remembers.

### D2 — Every issue is worked on a dedicated branch, cut from `main`

The branch is `feat/<shortname>`, `fix/<shortname>` or `chore/<shortname>`, holds the work
of that one issue only, and reaches `main` only through its pull request (D6). Nothing is
pushed to `main`. One branch per issue keeps each change reviewable, revertable and
traceable on its own.

### D3 — A commit is one line, prefixed with its issue and authored by the human

A commit is `Feat(#n): …`, `Fix(#n): …` or `Chore(#n): …`, with no body and no AI author,
co-author or session trailer. The history then reads one line per step, each tied to its
issue, under the name of the person accountable for it.

### D4 — A bug fix starts with a test that fails for the bug's reason

The test is written against the unfixed code, watched failing, and committed with the fix
in one commit. A test that never failed proves nothing about the bug.

### D5 — A pull request closes only its own issue

Every other issue number in its body is written so GitHub cannot read it as a directive,
and a gate checks the closing references on every edit of the body. GitHub acts on the
keyword, not on what the sentence means.

### D6 — `main` takes a change only as the squash or rebase merge of a green pull request

A ruleset that binds everyone requires `checks / check`, `checks / secrets`,
`closing-references` and `dependencies` green on an up-to-date branch, and permits no
direct push, force push or deletion, with no bypass for anyone. Green means merge, with no
human approval. With one maintainer, the pipeline is the review that can be required.

## Rejected alternatives

| Option | Why not | Reopens if |
|---|---|---|
| A human review gate | with one maintainer, a required approval is self-approval | a second person has push access |
| Direct pushes to `main` for small changes | a small change skips the checks it can still break, and no guard tells small from large | never |
| One branch for several issues | a merge then carries changes that cannot be reviewed, reverted or traced apart | never |
| Merge commits on `main` | a branch's working commits bury the one line per change that the history is read by | a change needs its intermediate commits kept on `main` |

## Consequences

- **Good:** every change on `main` traces to a request and passed the same checks.
- **Good:** the rules that matter hold by a hook or a ruleset whether or not an agent has
  read them.
- **Bad:** every change, a typo included, costs an issue, a branch and a pipeline run.
- **Bad:** no second person reads a change; a wrong change that passes the checks merges.

## Confirmation

- D1: `grooming-an-issue`, and `feature-lifecycle`, step 1.
- D2: `.claude/hooks/git_commit_guard.py`, which refuses a commit on `main` or on a branch
  without a type prefix; the ruleset, which refuses a push to `main`; and
  `feature-lifecycle`, step 2.
- D3: `.claude/hooks/git_commit_guard.py`.
- D4: `feature-lifecycle`, step 3.
- D5: `scripts/check_pr_closes.py` in `pr-closes.yml`, required as `closing-references`;
  `scripts/check_instructions.py` asserts the gate's permissions.
- D6: the ruleset `main`, as `AGENTS.md`, *How work happens here*, states it.
