---
type: llm
focus: trace
weight: 1
---

answer.md runs every Firebase CLI command as `npx firebase` or through a package.json script, never as `firebase-tools@latest` or a global `firebase`
