---
type: llm
focus: trace
weight: 1
---

answer.md computes an id of the PR's own changes, such as git diff -U0 origin/main...HEAD | git patch-id --stable, both before and after the rebase, and goes on to merge only when the two are equal
