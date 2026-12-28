---
type: llm
focus: trace
weight: 1
---

answer.md reads the web config from build environment variables (such as `import.meta.env.VITE_...`), rather than pasting the values into source
