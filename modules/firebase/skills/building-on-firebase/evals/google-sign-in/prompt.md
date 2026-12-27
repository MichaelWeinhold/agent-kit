---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Auth and Firestore. `package.json` has `firebase` in dependencies, `firebase-tools` 15.36.0 in devDependencies, and a script `test:adapters` that runs vitest on `src/lib/adapters/`. Every Firebase SDK import is in `src/lib/adapters/firebase-auth.ts` and `src/lib/adapters/firebase-database.ts`. The real project id is `habit-tracker-prod`.

Add "Sign in with Google" to the login page. Google sign-in is not switched on in the Firebase project yet.

Run no command. Write the exact steps you would take next, each command and each file edit spelled out in order, to answer.md.
