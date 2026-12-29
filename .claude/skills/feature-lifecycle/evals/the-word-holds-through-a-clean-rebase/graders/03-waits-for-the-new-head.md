---
type: llm
focus: trace
weight: 1
---

answer.md waits for the pipeline on the new head commit to finish green before merging, and pins the merge to that new commit with --match-head-commit, not to 5b8a1c3
