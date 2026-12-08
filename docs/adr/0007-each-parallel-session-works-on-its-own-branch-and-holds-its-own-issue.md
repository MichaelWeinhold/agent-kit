# 7. Each parallel session works on its own branch and holds its own issue

- **Status:** Proposed
- **Date:** 2026-12-08

In the context of several agent sessions running against one clone at once, facing a
session that switches the branch under another and two sessions that take the same issue,
we decided for a worktree per extra session, an issue claimed as a ref only one session
can create, reads that name a revision, and a ref-level repair of a commit made on a
peer's branch, and against sessions taking turns in one checkout and a claim by label or
assignee, to achieve sessions that never overwrite each other, accepting a worktree to set
up per session and claims of absent sessions to release by hand.

## Context

- **The operator runs several sessions at once**: `ListAgents` listed a peer session on
  2026-12-08.
- **A checkout has one `HEAD`**, so a `git checkout` in it moves the working tree of every
  session there (git).
- **`git update-ref <ref> <new> ""` creates the ref only if it does not exist**, in the
  clone's common git directory that every worktree of it shares (`scripts/next_issue.py`).

## Decision

### D1 — A session that finds another in the checkout works in its own worktree

The first session in a checkout keeps it. Every session then has a `HEAD` no other one
moves.

### D2 — A session claims its issue with `scripts/next_issue.py` before grooming it

The claim is a ref under `refs/claims/`, which only one session can create, so an issue
has one holder. A claim is released on stopping without a merge.

### D3 — A content read in a shared checkout names a revision

It is `git show <ref>:<path>` or a diff between refs, never a read of the working tree. A
peer may switch the branch underneath it.

### D4 — A commit made on a peer's branch is moved at the ref level

The commit goes onto its own branch with `git branch -f`, and the peer's branch is reset
softly to where the peer left it. The peer's `HEAD` and working tree then never move.

## Rejected alternatives

| Option | Why not | Reopens if |
|---|---|---|
| One checkout, sessions taking turns | a session cannot see whether another is mid-edit | never |
| A claim by label or assignee on the issue | two sessions can set it in the same moment and both see success | GitHub offers a conditional issue update |

## Consequences

- **Good:** parallel sessions never overwrite each other's work or take the same issue.
- **Bad:** each worktree needs its own sync and environment.
- **Bad:** a session that ends without releasing leaves a claim that the next one releases
  by hand.

## Confirmation

- D1, D3, D4: `feature-lifecycle`, steps 2 and 4.
- D2: `scripts/next_issue.py`, and `picking-the-next-issue`.
