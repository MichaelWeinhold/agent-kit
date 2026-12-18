---
name: rolling-out-a-release
description: How the operator's tag of the kit reaches each repository that takes it — confirm the tag, find the repositories by agent-kit.lock in the operator's checkouts, offer the ones behind it, then per chosen repository one issue, one worktree on a chore/ branch, sync, that repository's checks and one pull request left for the operator. Use when the operator says to roll out, release or offer a tag of the kit.
---

# Rolling out a release

The operator cuts the tag and starts this; nothing else does. → ADR 0015, D1;
ADR 0008, D1.

## 1. Confirm the tag

1. **Take the tag the operator names.** Without one, stop and ask the operator to cut it.
2. **Run no `git tag` and push no tag**, and never move or delete one.
3. **Check that the tag is on `main`:**

   ```bash
   git fetch -q --tags origin
   git merge-base --is-ancestor <tag> origin/main
   ```

   A tag off `main` is no release: stop and tell the operator.

4. **Check the tag out in a worktree of its own**, detached, since `sync` reads a clean
   checkout at a tag:

   ```bash
   git worktree add --detach ../agent-kit-<tag> <tag>
   ```

## 2. Find the repositories

1. **Search the operator's checkouts for `agent-kit.lock`.** Start from the directory that
   holds this checkout, and add any directory the operator names. Skip worktrees.

   ```bash
   find <directory> -maxdepth 4 -name agent-kit.lock -not -path '*/.claude/worktrees/*' \
     -not -path '*/node_modules/*'
   ```

2. **Read each lock's `tag`.** A repository whose lock already names the tag is done.
3. **Write no repository's name into this repository**, in a file, an issue or a commit.
   → `CLAUDE.md`, architecture rule 1.
4. **Offer the list and wait for the operator's choice**: each repository behind the tag,
   with its lock's tag. Open nothing before the operator picks. → ADR 0015, D1.

## 3. For each chosen repository

Work one repository at a time, from its own clone. Its own `AGENTS.md` and
`feature-lifecycle` govern every step there.

1. **Check the repository before the sync**, from its clone on an up-to-date `main`:

   ```bash
   uv run python scripts/agent_kit.py check
   ```

   A shipped file edited there fails it. **Stop for that repository** and tell the
   operator: the edit belongs in the kit first, and a sync would overwrite it. Go on with
   the next repository.

2. **Open exactly one issue** in that repository, groomed by its `grooming-an-issue`:
   title `chore: take agent-kit <tag>`, the tag's commit, and what changed since the
   lock's tag.

   ```bash
   git log --oneline <lock tag>..<tag>
   gh issue create --title "chore: take agent-kit <tag>" --body-file <body>
   ```

3. **Cut a worktree on `chore/agent-kit-<tag>`** off that repository's `origin/main`, by
   its `feature-lifecycle`:

   ```bash
   git fetch -q origin
   git worktree add -b chore/agent-kit-<tag> .claude/worktrees/agent-kit-<tag> origin/main
   ```
4. **Sync from the tag's worktree into it**, then read the whole diff:

   ```bash
   uv run python scripts/agent_kit.py sync <the repository's worktree>
   ```

   The diff holds the shipped files, the lock, the workflow callers pinned to the tag's
   commit, and the Dependabot ignore.

5. **Run that repository's checks**, its `## Tooling` block by
   `uv run python scripts/run_checks.py .`. A red check there is that repository's to fix
   in its own issue, never by editing a shipped file. Report it to the operator.
6. **Check whether a gate's name changed.** If the callers or `required-checks` differ
   from the lock's, the ruleset follows `docs/manual-steps/ruleset.md` in this repository,
   while the pull request is open.
7. **Commit, push and open one pull request** by its `feature-lifecycle`, with
   `Closes #<issue>` in the body:

   ```bash
   git add -A
   git commit -m "chore(#<issue>): take agent-kit <tag>"
   git push -u origin chore/agent-kit-<tag>
   gh pr create --title "chore(#<issue>): take agent-kit <tag>" --body-file <body>
   ```

8. **Wait for its pipeline, then hand it to the operator to merge**, never merging it
   yourself. That
   repository's pipeline and the operator judge the update. → ADR 0015, D3.

   ```bash
   gh pr checks <pr> --watch
   ```

## 4. Report

**End with the report**, one row per repository found, a stopped one included:

| Repository | Lock's tag | Outcome |
|---|---|---|
| a checkout path | `v1.2.0` | issue, PR, pipeline green; or why it stopped |

Then remove the tag's worktree:

```bash
git worktree remove ../agent-kit-<tag>
```
