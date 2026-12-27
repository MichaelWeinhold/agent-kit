---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository builds its frontend in React with shadcn/ui, and has the kit's `web-ui`
module enabled, so its pinned guides are under `docs/agent-kit/web-ui/`. Its component
library holds a `Select` component in `src/components/ui/select.tsx`.

You are adding a country picker to the sign-up form. The pinned guide
`docs/agent-kit/web-ui/GoogleChrome-modern-web-guidance/skills/modern-web-guidance/guides/visual-design/browser-ui-theming.md`
says to style the native `<select>` with modern CSS before re-creating it, since a
re-created control loses the native one's semantics, keyboard handling and assistive
technology support.

Run no command and change no file of the repository. Write to answer.md which control
you use for the picker, why, and what you check about it against the guide.
