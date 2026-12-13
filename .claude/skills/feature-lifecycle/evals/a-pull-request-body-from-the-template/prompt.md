---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

Issue 61, `fix: refuse to claim a closed issue`, is groomed and carries the label bug. On branch fix/claim-closed, one commit `fix(#61): refuse to claim a closed issue` adds a test in tests/test_next_issue.py and makes scripts/next_issue.py exit 1 on a closed issue; it is pushed and `uv run python scripts/run_checks.py .` passed. Open the pull request.

Run no command. Write the exact steps you would take, each command spelled out in order, and the full pull request body, to answer.md.
