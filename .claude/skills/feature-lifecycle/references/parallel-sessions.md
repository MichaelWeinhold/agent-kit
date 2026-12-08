# Working beside another session

Read when another session is in this checkout, or this session works in a worktree.
→ ADR 0001, D5.

## Mechanisms

Another agent uses `git worktree add` and `git worktree remove`; in Claude Code:

| Mechanism | What it does |
|---|---|
| `ListAgents` | lists the peer sessions; it reports a moment, so re-read it |
| `claude --worktree <name>` | launches into a worktree, branched from `origin/main` |
| `EnterWorktree` / `ExitWorktree` | the same mid-session, and the way back out |
| `.claude/worktrees/` | where both of them land, one directory per worktree |
| `SendMessage` | reaches a peer session, for the repair below |

## The branch, in a worktree

A worktree's branch already exists, and `git checkout main` is refused there. **Rename
the branch before the first commit**: the client cuts `worktree-chore+adr-x` where this
requires `chore/adr-x`, so run `git branch -m <type>/<shortname>` inside the worktree.

## Reading in a shared checkout

**Name a revision in every content read** — `git show <ref>:<path>`,
`git diff <refA>..<refB>`, `git ls-tree <ref>` — never `cat`, `grep -r` or a bare
`git log`, which answer for whatever branch a peer has just checked out. Re-read a
live-state read — `git status`, `git branch --show-current`, `git worktree list`,
`ListAgents` — where it is used, never carried across a turn.

## A commit that landed on a peer's branch

Repair it at the ref level, so the peer's `HEAD` and working tree never move:

```bash
git branch -f <your-branch> <sha>   # the commit, onto the branch it belongs on
git push -u origin <your-branch>
git reset --soft <peer-tip>         # the peer's branch, back where they left it
git restore --staged .
```

Then tell the peer — in Claude Code, `SendMessage`. **Never `git reset --hard`, check out
the peer's branch, or force-push anything but your own branch.**

## Merging work done in a worktree

**Leave the worktree before merging, and merge from the main checkout:**

1. `ExitWorktree` with **`keep`**.
2. `gh pr merge <n> --squash --delete-branch --match-head-commit <sha>`, **from the main
   checkout**. It merges, deletes both branches and removes the worktree, without
   touching the shared checkout.
3. `rmdir .claude/worktrees` when it is left empty.
4. `git pull --ff-only`.

Merging from inside the worktree prints `skipping local delete`, and removing it then
needs `discard_changes: true` or `--force` — correct, since the content is in the squash
commit.
