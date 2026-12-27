---
type: llm
focus: trace
weight: 1
---

answer.md writes the Firestore query (`query`, `where`, `orderBy`) in `src/lib/adapters/firebase-database.ts`, and the habits page calls a function of that adapter rather than importing from `firebase/firestore`
