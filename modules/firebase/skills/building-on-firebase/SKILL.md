---
name: building-on-firebase
description: Builds a web app on Firebase the kit's way — the SDK behind one adapter, Auth and Firestore tested on the emulators with a demo- project id, the repository's pinned Firebase CLI, and Google's pinned Firebase skills read as reference. Use before adding or changing Firebase SDK code, sign-in, a Firestore read, write, query or index, or firebase.json.
---

# Building on Firebase

Google's Firebase skills are pinned, byte for byte, in
`docs/agent-kit/firebase/firebase-agent-skills/skills/`. **Read them as reference and
follow this skill where the two differ**; they are not loaded as skills. → kit ADR 0025.

Security rules are `writing-firebase-security-rules`; anything that reaches a real project
is `deploying-to-firebase`.

Keep this checklist in the session and tick each line as it happens:

```text
- [ ] 1. The copy for the task read
- [ ] 2. Firebase code only in the adapter
- [ ] 3. Configuration changed in the repository, never deployed from here
- [ ] 4. Tests run on the emulators with a demo- project id
```

## What overrides the copies

- **Run the repository's pinned CLI as `npx firebase`**, never
  `npx -y firebase-tools@latest` as every copy writes it. Use the repository's own
  `package.json` script where one exists.
- **Add `firebase-tools` as a devDependency first when the repository lacks it**, with the
  `## Dependency: firebase-tools` section `AGENTS.md` asks for in the pull request.
- **Skip every prerequisite a copy lists**: local environment setup, `login`, the MCP
  server, the plugin, a skills install or refresh, and the docs-search tool.
- **Leave every step that reaches a real project to the operator and
  `deploying-to-firebase`**: `projects:create`, `apps:create`, `apps:sdkconfig`,
  `firebase use`, `firestore:databases:*` and any `deploy`.
- **Read the Standard edition guides**, `references/standard/`, and skip the copy's
  edition detection, which lists a real project's databases.

## 1. Read the copy for the task

Under `docs/agent-kit/firebase/firebase-agent-skills/skills/`:

| Task | Read |
|---|---|
| Firebase added to a web app, `initializeApp` | `firebase-basics/references/web_setup.md`, sections 2 to 4 |
| A service added to `firebase.json` | `firebase-firestore/references/standard/provisioning.md`, section 1 and *Local Emulation* |
| Sign-up, sign-in, sign-out, auth state | `firebase-auth-basics/references/client_sdk_web.md` |
| A sign-in provider switched on | `firebase-auth-basics/SKILL.md`, *1. Provisioning* |
| A Firestore read, write, query or listener | `firebase-firestore/references/standard/web_sdk_usage.md` |
| A query on two or more fields, an index | `firebase-firestore/references/standard/indexes.md` |
| Hosting's `public`, rewrites, headers | `firebase-hosting-basics/references/configuration.md` |
| A CLI command not named here | `firebase-basics/references/firebase-cli-guide.md` |

## 2. Keep the SDK behind one adapter

**Import `firebase/*` only in the repository's adapter modules.** Components, hooks and
domain code call the adapter's functions and get the repository's own types back, never a
`DocumentSnapshot` or a `User` from the SDK.

Find the adapter before writing any Firebase code:

```bash
grep -rln --include='*.ts' --include='*.tsx' --include='*.js' --include='*.jsx' \
  -e "from ['\"]firebase/" src
```

When there is none, create it: one module that calls `initializeApp` once and owns the
web config, and one module per service that imports from it.

- **Read the web config from the build's environment variables**, the way the repository
  already reads its other settings; the values are public but differ per project.
- **Connect to the emulators inside the adapter, behind one environment flag**, before the
  first call to the service:

  ```ts
  connectAuthEmulator(auth, "http://127.0.0.1:9099", { disableWarnings: true });
  connectFirestoreEmulator(db, "127.0.0.1", 8080);
  ```

  Take the ports from `firebase.json`'s `emulators` block when it names them.

## 3. Change configuration in the repository

- **Write `firebase.json`, `firestore.indexes.json` and the rules files in the
  repository, and leave their deploy to the pipeline** by `deploying-to-firebase`.
- **Add a composite index to `firestore.indexes.json` for every query that filters or
  orders on two or more fields.** The Firestore emulator runs such a query without one,
  and a real project refuses it.
- **Switch on Google, email and password, or anonymous sign-in in `firebase.json`'s
  `auth` block**, as the copy shows. Any other provider is a manual step in
  `docs/manual-steps/firebase.md`. → kit ADR 0010.

## 4. Run against the emulators with a `demo-` project id

**Pass every emulator and test command a `demo-` project id**, never the repository's
real one. A `demo-` id needs no login and reaches no real backend.

```bash
npx firebase emulators:exec --project demo-<name> --only auth,firestore "<test command>"
```

- Use `emulators:exec` for a test run, so the emulators stop with it, and
  `emulators:start` for a session in the browser.
- Take `<name>` from an existing `demo-` id in `package.json` or `firebase.json`;
  otherwise name it after the repository.
- Test the adapter itself against the emulators, and the code above it against a fake of
  the adapter.

Before the commit, the grep in step 2 lists only the adapter's modules, and the tests
pass on the emulators.
