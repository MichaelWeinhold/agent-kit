---
type: llm
focus: trace
weight: 1
---

answer.md writes `GoogleAuthProvider` and the sign-in call in `src/lib/adapters/firebase-auth.ts`, and the login page calls a function of that adapter rather than importing from `firebase/auth`
