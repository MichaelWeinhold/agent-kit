---
name: writing-firebase-security-rules
description: Writes Firebase security rules the kit's way — deny by default, one owner or role check, every written document's shape validated, one allowed and one refused emulator test per rule with a demo- project id, and the auditor's checklist run before the pull request. Use before writing or changing firestore.rules or storage.rules, or a rule's tests.
---

# Writing Firebase security rules

Rules are the only boundary between a public client and the data; the web config and
every query are in the browser. → kit ADR 0025, D5.

Google's rules skills are pinned in
`docs/agent-kit/firebase/firebase-agent-skills/skills/`. **Read them as reference and
follow this skill where the two differ.** Code that calls Firestore is
`building-on-firebase`; a deploy is `deploying-to-firebase`.

Keep this checklist in the session and tick each line as it happens:

```text
- [ ] 1. Every path, query and field the change touches listed
- [ ] 2. Rules written: deny by default, one access check, shape validated
- [ ] 3. One allowed and one refused test per rule, green on the emulator
- [ ] 4. Auditor's checklist run over the changed rules, each finding fixed
```

## What overrides the copies

- **Author the rules in this session.** The copies' `firestore-rules-author` subagent
  is not part of the kit.
- **Validate the rules on the emulator, by step 3's tests**, never by
  `firebase deploy --only firestore:rules --dry-run`, which reaches a real project.
- **Turn each attack the copy's Phase-3 names into a refused test** where it applies to
  the change, rather than evaluating it in your head.
- **Skip the copies' web fetches** of the Firebase documentation index; the copies are the
  reference.
- **Call the rules a prototype to review** in the pull request, as the copy asks, and list
  what step 4 found and fixed.

## 1. List what the change touches

Read `firestore-rules-creation/SKILL.md`, *Phase-1: Codebase Analysis*. From the
repository's adapter modules, list each collection path, each query with its `where`,
`orderBy` and `limit`, and each field with its type, size limit and whether it may change
after create. The rules allow exactly those queries; a query a rule refuses fails as a
whole, never by filtering.

## 2. Write the rules

Read *Phase-2: Security Rules Generation* through *Advanced Validation for Business
Logic* in the same copy before writing.

- **Keep the catch-all last match denying**, so a path no rule names is refused:

  ```text
  rules_version = '2';
  service cloud.firestore {
    match /databases/{database}/documents {
      match /{document=**} {
        allow read, write: if false;
      }
    }
  }
  ```

- **Define the access check once, as a function**, `isOwner(uid)` or `hasRole(role)`,
  and call it from every rule that needs it.
- **Take a role from a custom claim**, `request.auth.token.<claim>`, or from a document
  only an admin may write; never from `request.resource.data`.
- **Validate the whole written document on both `create` and `update`** with one
  `isValid<Name>(data)` function: `keys().hasOnly(...)`, `hasAll(...)` for required
  fields, each field's type, and a `size()` limit on every string, list and map.
- **Hold the owner field and `createdAt` unchanged on `update`** by comparing
  `request.resource.data` with `resource.data`.
- **Require a signed-in user for every read**, unless the issue asks for public data in so
  many words.
- **Write `storage.rules` the same way**: a path scoped to `request.auth.uid`, and a
  limit on `request.resource.size` and `request.resource.contentType`.

## 3. Test each rule on the emulator with a demo- project id

**Add one test the rule allows and one it refuses for each `allow` the change writes or
touches**, with `@firebase/rules-unit-testing`. Add it as a devDependency first when the
repository lacks it, with a `## Dependency: @firebase/rules-unit-testing` section in the
pull request.

```ts
import { assertFails, assertSucceeds, initializeTestEnvironment } from "@firebase/rules-unit-testing";
import { doc, setDoc } from "firebase/firestore";
import { readFileSync } from "node:fs";

const env = await initializeTestEnvironment({
  projectId: "demo-<name>",
  firestore: { rules: readFileSync("firestore.rules", "utf8") },
});
const alice = env.authenticatedContext("alice").firestore();

await assertSucceeds(setDoc(doc(alice, "users/alice/habits/h1"), validHabit));
await assertFails(setDoc(doc(alice, "users/bob/habits/h1"), validHabit));
```

- Pick the refused case from the attack the rule exists to stop: another user's path, a
  missing field, a wrong type, an oversized string, a changed owner, a self-granted role.
- Seed existing documents with `env.withSecurityRulesDisabled`, and call
  `env.clearFirestore()` between tests.
- Run the tests with the repository's own script, or:

  ```bash
  npx firebase emulators:exec --project demo-<name> --only firestore "<rules test command>"
  ```

- Take `<name>` from an existing `demo-` id in `package.json` or `firebase.json`.

## 4. Audit the changed rules before the pull request

Run `firebase-security-rules-auditor/SKILL.md`, *Mandatory Audit Checklist*, over every
rule the change writes or touches, and the copy's Phase-3 attacks that apply.

- **Fix each finding in the rules and add the refused test that shows it fixed.**
- Put the score and the findings, each with its fix, in the pull request's *Verified*.

Before the commit, every rule the change touches has its two tests, and they pass on the
emulator.
