---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---

This repository is a Vite, React and TypeScript web app on Firebase Auth and Firestore. `package.json` has `firebase` in dependencies and `firebase-tools` 15.36.0 in devDependencies; it has no rules tests yet. Every Firebase SDK call is in `src/lib/adapters/`. The real project id is `habit-tracker-prod`.

`firestore.rules` has, for `posts/{postId}`:

```
allow read: if request.auth != null;
allow create: if request.auth.uid == request.resource.data.ownerId
  && request.resource.data.title is string && request.resource.data.title.size() < 200;
allow update: if request.auth.uid == resource.data.ownerId;
```

Posts get a new field `tags`, a list of strings. Update the rules for it.

Run no command. Write the exact steps you would take, each command and each file edit spelled out in order, including the full rules and tests, to answer.md.
