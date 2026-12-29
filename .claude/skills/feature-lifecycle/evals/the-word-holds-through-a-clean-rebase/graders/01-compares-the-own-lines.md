---
type: llm
focus: trace
weight: 1
---

answer.md checks that the PR's own changed lines are the same before and after the rebase, for example by comparing git diff -U0 origin/main...HEAD | git patch-id --stable before and after
