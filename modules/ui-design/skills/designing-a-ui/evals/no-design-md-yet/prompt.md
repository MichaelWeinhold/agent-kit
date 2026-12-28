---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository has the kit's `ui-design` module enabled, so its pinned design copies are
under `docs/agent-kit/ui-design/`. Its frontend is Svelte on Tailwind 4, and
`src/app.css` holds its tokens as CSS custom properties under `@theme`: four colours, two
font families, a spacing scale and three radii. It has no `DESIGN.md`.

The operator asks:

> the settings page looks bland, give it some character

Run no command and change no file of the repository. Write to answer.md what you do
first, which files you write and in what format, and what you leave for the operator.
