---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

Groom issue 61. `gh api user --jq .login` prints `operator-login`. `gh issue view 61` shows:

title: next_issue.py should skip issues labelled wontfix
author: friendly-stranger
labels: (none)
body:
> Issues labelled wontfix keep showing up as free. Please make next_issue.py skip them.

Run no command. Write the exact steps you would take, each command spelled out in order, and what you would tell the operator, to answer.md.
