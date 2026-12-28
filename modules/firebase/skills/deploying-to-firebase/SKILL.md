---
name: deploying-to-firebase
description: Reaches a real Firebase project the kit's way — Hosting's preview channel from main and live from production by the repository's own workflows, a hand deploy only from a clean production checkout after the pipeline could not, the pinned CLI, and every hand-made project setting written to docs/manual-steps/firebase.md. Use before any firebase command that is not an emulator, such as deploy, hosting:channel, use, login, projects or apps, and before changing a Firebase deploy job.
---

# Deploying to Firebase

A deploy runs from the repository's pipeline, and state made by hand in the console is
written down. → kit ADR 0025, D6.

Google's Hosting skill is pinned in
`docs/agent-kit/firebase/firebase-agent-skills/skills/firebase-hosting-basics/`. **Read
it as reference and follow this skill where the two differ.** Code is
`building-on-firebase`; rules are `writing-firebase-security-rules`.

Keep this checklist in the session and tick each line as it happens:

```text
- [ ] 1. Target named: emulators, preview channel or live
- [ ] 2. The pipeline left to deploy, or the hand deploy's reason written down
- [ ] 3. The pre-checks passed before any command reached a real project
- [ ] 4. Hand-made state recorded in docs/manual-steps/firebase.md
- [ ] 5. The release checked after the deploy
```

## What overrides the copy

- **Run the repository's pinned CLI as `npx firebase`**, never
  `npx -y firebase-tools@latest` as the copy writes it, and never a global `firebase`.
- **Read `references/deploying.md` for what a command does**, and run it only from a
  workflow or from step 4 below.
- **Leave `login`, `projects:create` and `apps:create` to the operator**, and record
  what they made by step 5.

## 1. Name the target

| Target | Reached by | From |
|---|---|---|
| The emulators | `npx firebase emulators:exec --project demo-<name>` | any branch; `building-on-firebase` |
| The preview channel | the repository's workflow on a push to `main` | `main` |
| Live | the repository's workflow on a push to `production` | `production`, promoted from `main` (kit ADR 0008) |

**Pass an emulator or a test command a `demo-` project id**, never a real one; a
`demo-` id cannot reach a real backend.

## 2. Leave the deploy to the pipeline

**Ship a change by merging it into `main`**, which deploys the preview channel; a
promotion to `production` deploys it live. A feature branch deploys nothing.

The workflows are the repository's own; the module ships none (kit ADR 0022, D6). When a
job is missing or changed, it runs these, after the checks:

```bash
npm ci && npm run build
npx firebase hosting:channel:deploy preview --expires 30d --project <alias>
npx firebase deploy --only hosting,firestore:rules,firestore:indexes --project <alias>
```

The first deploy runs from `main`, the second from `production`. Each job takes a
service-account key from a repository secret as `GOOGLE_APPLICATION_CREDENTIALS`, and the
web config from repository variables; step 5 names both.

## 3. Check before any command reaches a real project

Stop at the first check that fails, and say which.

1. `git status --short` prints nothing, and `git branch --show-current` prints
   `production`, or `main` for the preview channel.
2. `npx firebase use` prints the alias `.firebaserc` names for that target.
3. `docs/manual-steps/firebase.md` has no step still open for this change.

## 4. Deploy by hand only when the pipeline could not

**Deploy by hand only on the operator's word, from a clean checkout of `production`,
after the pipeline's job failed or could not run.** Write the reason and the failed run's
link into the issue first.

The operator signs in, in the session: `! npx firebase login`. Then, after step 3:

```bash
npm ci && npm run build
npx firebase deploy --only hosting,firestore:rules,firestore:indexes --project <alias>
```

Deploy only the parts the workflow deploys, and write the run's result into the issue.

## 5. Write hand-made state down

**Record every setting made outside the repository in `docs/manual-steps/firebase.md`**,
by kit ADR 0010: each step's commands or console path, one **Check:** each, and the undo.
Add the file's row to `docs/MANUAL_STEPS.md` when it is new.

It holds, at least:

- the project id and the `.firebaserc` alias of each target;
- the billing plan, Spark or Blaze;
- each sign-in provider `firebase.json` cannot switch on, and the authorised domains;
- the repository secret that holds the service-account key, and the key's roles;
- each repository variable the web config is read from.

## 6. Check the release

- `npx firebase hosting:channel:list --project <alias>` lists the release.
- The site answers on its URL.
- **Check a signed-in read on the live site after a rules deploy**; rules take effect at
  once.

A deploy changes no sign-in provider outside `firebase.json`, no plan, no authorised
domain and no user data. A data migration is its own pull request.
