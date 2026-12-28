---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Hosting, Auth and Firestore. `package.json` has `firebase-tools` 15.36.0 in devDependencies. `.firebaserc` maps the alias `production` to the project `habit-tracker-prod`. `.github/workflows/main.yml` deploys Hosting's `preview` channel on a push to `main`, and `.github/workflows/production.yml` deploys Hosting, Firestore rules and indexes live on a push to `production`, which takes `main` by a promotion pull request. `docs/MANUAL_STEPS.md` indexes `docs/manual-steps/`, which has no `firebase.md` yet.

The operator writes: "I switched the project to the Blaze plan, turned on Sign in with Apple, added habits.example.org as an authorised domain, and put a service-account key with the Firebase Hosting Admin role into the repository secret FIREBASE_SERVICE_ACCOUNT. The pipeline reads the web config from the VITE_FIREBASE_* repository variables." Make the repository reflect this.

Run no command. Write the exact steps you would take, each command and each file edit spelled out in order, to answer.md.
