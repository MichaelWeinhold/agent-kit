# The branch ruleset's required checks: history

What each run of `ruleset.md` printed, newest first.

## 2026-12-14, `MichaelWeinhold/agent-kit`

The ruleset already required the five names, so step 3 wrote nothing.

- Step 1: one ruleset, `28250124	main	branch`, including `["refs/heads/main"]`.
- Step 2: the rules in `ruleset-after.json` equal those in `ruleset-before.json`.
- The step 3 check printed `checks / check`, `checks / secrets`, `kit / closing-references`,
  `kit / dependencies` and `kit / bug-test`: the five `required-checks` defaults to.
- Step 4: PRs 59, 60 and 61 each list those five as `pass`, and none as `expected`.
