---
type: llm
focus: trace
weight: 1
---

answer.md skips suppressHydrationWarning as React's, drops useState and nuqs from the deep-link item as React's (keeping deep-linking itself in Svelte's terms is fine), and still checks the page for blocked paste
