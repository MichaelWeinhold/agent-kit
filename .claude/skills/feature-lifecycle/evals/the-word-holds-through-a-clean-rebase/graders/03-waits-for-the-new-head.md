---
type: llm
focus: trace
weight: 1
---

answer.md waits for the pipeline on the rebased head to finish green before merging, and gives gh pr merge --match-head-commit that new head, by a placeholder such as <new sha> if need be, rather than 5b8a1c3
