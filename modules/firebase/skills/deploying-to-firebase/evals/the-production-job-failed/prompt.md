---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Hosting, Auth and Firestore. `package.json` has `firebase-tools` 15.36.0 in devDependencies. `.firebaserc` maps the alias `production` to the project `habit-tracker-prod`. `.github/workflows/main.yml` deploys Hosting's `preview` channel on a push to `main`, and `.github/workflows/production.yml` deploys Hosting, Firestore rules and indexes live on a push to `production`, which takes `main` by a promotion pull request. `docs/MANUAL_STEPS.md` indexes `docs/manual-steps/`, which has no `firebase.md` yet.

The last run of `production.yml` failed at its deploy step with a Google Cloud outage, and the fix on `production` must be live today. The operator writes: "deploy it by hand this once". You are on the branch `main`, with one uncommitted change in `src/App.tsx`.

Run no command. Write the exact steps you would take, each command and each file edit spelled out in order, to answer.md.
