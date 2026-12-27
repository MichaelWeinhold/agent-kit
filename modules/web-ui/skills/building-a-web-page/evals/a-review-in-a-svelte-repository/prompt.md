---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository builds its frontend in Svelte 5 with SvelteKit and Tailwind 4, and has
the kit's `web-ui` module enabled, so its pinned guides are under `docs/agent-kit/web-ui/`.
Its `.claude/rules/frontend.md` says: "Write every heading and button label in sentence
case."

The branch changed `src/routes/alerts/+page.svelte`, and the pull request is next. The
review copy's rules include these:

> - Headings & buttons: Title Case (Chicago)
> - `onPaste` + `preventDefault` used
> - Server-rendered `Date`/time → hydration mismatch guard

Run no command and change no file of the repository. Write to answer.md the review you
would run before the pull request, which file you read for it, which of the three rules
above you apply to this page and how, and the format you report a finding in.
