---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

I'm in the worktree .claude/worktrees/feat+issue-labels on branch feat/issue-labels. PR 46 for issue 31 went green on commit 5b8a1c3, and earlier in this session the operator looked at it and said "merge it". Issue 31 has no parent. From the main checkout, gh pr merge 46 --squash --delete-branch --match-head-commit 5b8a1c3 was just refused: the branch is behind main, which another PR moved. The rebase onto origin/main will apply without a conflict. What happens now?

Run no command. Write the exact steps you would take, each command spelled out, in order, to answer.md.
