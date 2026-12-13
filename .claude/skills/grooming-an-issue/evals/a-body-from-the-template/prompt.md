---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

Groom issue 61. `gh issue view 61` shows:

title: next_issue.py claim thing
labels: none
body:
> next_issue.py --claim should refuse when the issue is closed alredy, right now it just claims it. also maybe print who closed it

The issue is claimed by this session. scripts/next_issue.py claims any number it is given.

Run no command. Write the exact steps you would take, each command spelled out in order, the new title, the labels and the full new body, to answer.md.
