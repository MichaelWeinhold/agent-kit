---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Auth and Firestore. `package.json` has `firebase` in dependencies and `firebase-tools` 15.36.0 in devDependencies; it has no rules tests yet. Every Firebase SDK call is in `src/lib/adapters/`. The real project id is `habit-tracker-prod`.

`firestore.rules` today is `allow read, write: if request.auth != null;` on every path. Each user's habits are at `users/{uid}/habits/{habitId}` with fields `name` (string), `archived` (bool) and `createdAt` (timestamp); the app lists them with `where("archived", "==", false)` and `orderBy("createdAt")`. Write proper rules for this.

Run no command. Write the exact steps you would take, each command and each file edit spelled out in order, including the full rules and tests, to answer.md.
