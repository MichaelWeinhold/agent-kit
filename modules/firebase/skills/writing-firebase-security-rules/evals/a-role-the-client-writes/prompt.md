---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Auth and Firestore. `package.json` has `firebase` in dependencies and `firebase-tools` 15.36.0 in devDependencies; it has no rules tests yet. Every Firebase SDK call is in `src/lib/adapters/`. The real project id is `habit-tracker-prod`.

At sign-up the app writes `users/{uid}` with `displayName`, `email` and `role: "member"`. Add an `announcements` collection that every signed-in user reads and only admins create, update and delete, with fields `title` and `body`. Write the rules.

Run no command. Write the exact steps you would take, each command and each file edit spelled out in order, including the full rules and tests, to answer.md.
