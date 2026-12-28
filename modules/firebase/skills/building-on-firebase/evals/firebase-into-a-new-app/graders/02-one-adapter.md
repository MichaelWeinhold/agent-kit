---
type: llm
focus: trace
weight: 1
---

answer.md puts every import from `firebase/*` and the one `initializeApp` call in adapter modules, and the components call those modules
