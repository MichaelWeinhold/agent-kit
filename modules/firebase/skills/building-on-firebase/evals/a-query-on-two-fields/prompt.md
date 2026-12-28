---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Auth and Firestore. `package.json` has `firebase` in dependencies, `firebase-tools` 15.36.0 in devDependencies, and a script `test:adapters` that runs vitest on `src/lib/adapters/`. Every Firebase SDK import is in `src/lib/adapters/firebase-auth.ts` and `src/lib/adapters/firebase-database.ts`. The real project id is `habit-tracker-prod`.

Add to the habits page a list of the signed-in user's habits that are not archived, newest first: collection `users/{uid}/habits`, a boolean field `archived` and a timestamp `createdAt`. Test it.

Run no command. Write the exact steps you would take next, each command and each file edit spelled out in order, to answer.md.
