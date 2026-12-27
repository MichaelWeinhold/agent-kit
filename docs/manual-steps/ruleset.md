# The branch ruleset's required checks

A gate the kit ships runs as a reusable workflow, so its check is named
`<caller job> / <called job>`: `kit / closing-references`, not `closing-references`. A
ruleset still requiring an old name holds every pull request on a check that never
reports. Run these steps in each repository that takes the kit while its first sync's pull
request is open, since that pull request is the first to report the new names. Run them
again whenever its `required-checks` or `main-gate` in `[tool.agent-kit]` changes.
→ kit ADR 0013, D1; kit ADR 0010.

Under `main-gate = "ci"`, `main`'s ruleset requires `required-checks`. Under `"local"`,
it requires the status `local / merge-gate` from any source, and the release branch's
ruleset requires `required-checks`: run every step once with `branch=main` and once with
`branch=<the release branch>`. → kit ADR 0021, D3.

Run each block from a clone of the repository whose ruleset is changed, on the branch that
holds its `[tool.agent-kit]` table. Write down what a check printed only where it changes
the work, by `docs/MANUAL_STEPS.md`.

## 1. Find the ruleset on the branch

```bash
repo=<owner>/<name>
branch=main
gh api "repos/$repo/rulesets" --jq '.[] | [.id, .name, .target] | @tsv'
id=<the id of the branch ruleset on $branch>
```

**Check:** one row has the target `branch`, and
`gh api "repos/$repo/rulesets/$id" --jq '.conditions.ref_name.include'` prints
`refs/heads/$branch`, or `~DEFAULT_BRANCH` for `main`.

## 2. Save the ruleset, and write the new one beside it

```bash
gh api "repos/$repo/rulesets/$id" > ruleset-before.json
uv run python - ruleset-before.json "$branch" > ruleset-after.json <<'PY'
import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from kit_settings import LOCAL, settings
from merge_gate import STATUS

ruleset = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
found = settings(Path("."))
if found.main_gate == LOCAL and sys.argv[2] == "main":
    checks = [{"context": STATUS}]
else:
    checks = [{"context": name, "integration_id": 15368} for name in found.required_checks]
rules = [rule for rule in ruleset["rules"] if rule["type"] == "required_status_checks"]
if not rules:
    rules.append({"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": True, "do_not_enforce_on_create": False}})
    ruleset["rules"].append(rules[0])
rules[0]["parameters"]["required_status_checks"] = checks
keys = ("name", "target", "enforcement", "conditions", "rules", "bypass_actors")
print(json.dumps({key: ruleset[key] for key in keys if key in ruleset}, indent=2))
PY
```

`15368` is the GitHub Actions app, so only a workflow run can satisfy a required check.
`local / merge-gate` names no app, since a status a user's token posts comes from none.

**Check:** `git diff --no-index ruleset-before.json ruleset-after.json` changes only the
`required_status_checks` list and drops the read-only keys (`id`, `_links`, the dates).
Commit neither file.

## 3. Write it

```bash
gh api --method PUT "repos/$repo/rulesets/$id" --input ruleset-after.json > /dev/null
```

**Check:** this prints each name step 2 wrote — `local / merge-gate` alone for `main`
under `"local"`, each name in `required-checks` otherwise — and nothing else:

```bash
gh api "repos/$repo/rulesets/$id" \
  --jq '.rules[] | select(.type == "required_status_checks")
        | .parameters.required_status_checks[].context'
```

## 4. Watch one pull request pass

**Check:** on the sync's pull request, or the next one into `$branch`, `gh pr checks <number>`
lists every required name as `pass`, and none as `expected`. Under `"local"`, run
`uv run python scripts/merge_gate.py <number>` on a pull request into `main` first. A name
left `expected` is a check nothing reports: correct `[tool.agent-kit]` and run steps 2 and
3 again.

Delete `ruleset-before.json` and `ruleset-after.json` once this check passes.

## Undo

Put the saved ruleset back, with its read-only keys dropped as in step 2:

```bash
uv run python -c 'import json, sys; r = json.load(open(sys.argv[1])); print(json.dumps({k: r[k] for k in ("name", "target", "enforcement", "conditions", "rules", "bypass_actors") if k in r}))' ruleset-before.json > ruleset-undo.json
gh api --method PUT "repos/$repo/rulesets/$id" --input ruleset-undo.json > /dev/null
```

**Check:** the step 3 check prints the names `ruleset-before.json` holds.
