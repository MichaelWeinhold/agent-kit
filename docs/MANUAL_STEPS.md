# Manual steps

State made by hand outside this repository, and how to make it again. → kit ADR 0010.

- **Each file holds the commands, one check each, and the undo.**
- **Each file holds how its steps are done now**; git holds how they got there.
- **What a run printed is written down only where it changes the work**: in the issue
  when it changes how the issue is handled, in the pull request's body, by its template,
  when it changes what the pull request delivers.
- **Keep this index to one row per file.**

| File | What it makes |
|---|---|
| `manual-steps/ruleset.md` | the branch ruleset's required checks, in each repository that takes the kit |
| `manual-steps/production.md` | in the kit alone: the `production` branch, its ruleset and the `v*` tag ruleset |
| `manual-steps/repository-page.md` | in the kit alone: the description, topics, tabs, vulnerability reporting, Releases and social preview |
