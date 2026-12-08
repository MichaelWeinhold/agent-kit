---
name: feature-lifecycle
description: The Definition of Done for this repository — issue, feature branch, the local checks, single-line prefixed commit, PR, green pipeline, squash merge. Use before starting any feature, fix or chore, before every commit, and before reporting any work finished.
---

# Working a change from issue to merge

A change is **done** only when every step below has happened, **in this order**. Until
then, never report it as finished or hand it over.

Keep this checklist in the session and tick each line as it happens:

```text
- [ ] 1. Issue claimed, groomed, reported back
- [ ] 2. Own branch, cut from main, verified before the first edit
- [ ] 3. Local checks green; on a bug, the red test came first
- [ ] 4. One-line prefixed commit, pushed
- [ ] 5. PR open, closing references read back
- [ ] 6. Pipeline finished and green
- [ ] 7. Merged at the green commit, parent count read, /clear asked for
```

Read a reference file when its case applies, and only then:

| The case | Read |
|---|---|
| another session is in this checkout, or this session works in a worktree | `references/parallel-sessions.md` |
| the issue carries `bug` | `references/bug-reproduction.md` |
| the issue is a research issue, or its ADR's pull request is being opened | `references/research-issue.md` |

## 1. There is an issue, and it has been groomed

- An issue number was handed over → groom it with the `grooming-an-issue` skill, report
  the grooming back, then follow it.
- A description was handed over → open the issue first with `gh issue create`, in the
  shape `grooming-an-issue` gives, with the description verbatim as the original
  request; report it back, then follow it. A description of something behaving wrongly
  opens as `gh issue create --label bug`, titled `Fix:`, because step 3 reads that label.

**Claim the number before grooming it**, with the session name `ListAgents` prints:
`uv run python scripts/next_issue.py --claim <n> --by <name>`. Exit 1 names the holder:
stop and tell the operator. → ADR 0001, D5.

Cut no branch before the issue exists and reads correctly.

## 2. It is on its own feature branch, cut from `main`

**Find out who else is in this checkout, before the branch.** The first session in a
checkout keeps it. A session that finds another already there works in its own worktree,
by `references/parallel-sessions.md`.

In the shared checkout:

```bash
git checkout main && git pull
git checkout -b <type>/<shortname>
```

`feat/<shortname>` for a capability, `fix/<shortname>` for a bug, `chore/<shortname>` for
the rest.

**Verify the branch before the first edit.** The commit guard refuses a wrong branch but
cannot move work already made there.

## 3. All the checks pass locally, with no errors

Run the `## Tooling` block in `AGENTS.md`, not a copy. **Never let CI be the first place
the checks run.**

**On an issue labelled `bug`, a failing test comes before the fix**, by
`references/bug-reproduction.md`.

## 4. It is committed

Commit as soon as a **meaningful partial implementation** stands — not once at the end.

- **One line.** No description, no body, no second `-m`.
- **Prefixed with the issue number**: `Feat(#<n>): …` for a capability, `Fix(#<n>): …`
  for a bug, `Chore(#<n>): …` for the rest. Example:
  `Fix(#12): refuse a commit on a branch this session did not switch to`.
- Only an incidental one-off — a typo, a formatting fix — may be a plain one-liner with
  no prefix.
- **The author is the human.** No `Co-Authored-By: Claude`, no "generated with" footer, no
  `Claude-Session:` line, no session link.

A refusal from the commit hook prints its reason: **fix the message, never work around
the hook.**

Push after each commit:

```bash
git push -u origin <branch>
```

A commit that landed on a peer's branch is repaired by `references/parallel-sessions.md`.

## 5. A PR is open

```bash
gh pr create
```

**The only issue a pull request may close is its own** — the number in the branch's
commit prefix. Write `Part of #<n>` when the merge advances an issue without finishing
it. The PR description carries no attribution footer.

**Write every other number so GitHub cannot read it as a directive.** GitHub closes the
issue after `close`, `closes`, `closed`, `fix`, `fixes`, `fixed`, `resolve`, `resolves` or
`resolved`, with or without a colon, anywhere in the body and whatever the sentence
means. Write `issue 62`, or move the number away from the keyword.

Then read back what GitHub derived:

```bash
gh pr view <n> --json closingIssuesReferences
```

`pr-closes.yml` asserts this on every PR, and the ruleset requires its
`closing-references` check; still read the references back. → ADR 0001, D3.

## 6. The pipeline has finished and is green

Note the commit the pipeline runs on, then wait for it:

```bash
gh pr view <n> --json headRefOid --jq .headRefOid
gh pr checks <n> --watch
```

A pipeline still running is not done. On failure:

```bash
gh run view <id> --log
```

Fix, commit, push, and wait again until green. If the branch is behind, rebase onto
`origin/main` — never a worktree's local `main`, which nothing here updates:

```bash
git fetch origin && git rebase origin/main && git push --force-with-lease
```

## 7. It is merged

Merge the commit step 6 watched go green, and no other:

```bash
gh pr merge <n> --squash --delete-branch --match-head-commit <sha>
```

Only once step 6 is green. A refusal means the branch moved after the pipeline ran: go
back to step 6. → `AGENTS.md`, *How work happens here*.

Work done in a worktree is merged from the main checkout, by
`references/parallel-sessions.md`.

**If the issue has a parent, read the parent's count.** `gh issue view <parent>` at `n/n`
means this was the last open child: run `scripts/check_issue_umbrellas.py`, then close the
parent, since GitHub does not.

Only now is the change done, and only now is it reported as finished.

**Once the merge is reported, ask the operator for `/clear` before starting another
issue.** → ADR 0001, D9.
