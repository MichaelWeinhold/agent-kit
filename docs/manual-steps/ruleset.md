# The branch ruleset's required checks

A gate the kit ships runs as a reusable workflow, so its check is named
`<caller job> / <called job>`: `kit / closing-references`, not `closing-references`. A
ruleset still requiring an old name holds every pull request on a check that never
reports. Run these steps in each repository that takes the kit while its first sync's pull
request is open, since that pull request is the first to report the new names. Run them
again whenever its `required-checks` in `[tool.agent-kit]` changes.
→ kit ADR 0013, D1; kit ADR 0010.

Run each block from a clone of the repository whose ruleset is changed, on the branch that
holds its `[tool.agent-kit]` table. Write down what a check printed only where it changes
the work, by `docs/MANUAL_STEPS.md`.

## 1. Find the ruleset on `main`

```bash
repo=<owner>/<name>
gh api "repos/$repo/rulesets" --jq '.[] | [.id, .name, .target] | @tsv'
id=<the id of the branch ruleset on main>
```

**Check:** one row has the target `branch`, and
`gh api "repos/$repo/rulesets/$id" --jq '.conditions.ref_name.include'` prints
`~DEFAULT_BRANCH` or `refs/heads/main`.

## 2. Save the ruleset, and write the new one beside it

```bash
gh api "repos/$repo/rulesets/$id" > ruleset-before.json
uv run python - ruleset-before.json > ruleset-after.json <<'PY'
import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from kit_settings import settings

ruleset = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
checks = [{"context": name, "integration_id": 15368} for name in settings(Path(".")).required_checks]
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

**Check:** `git diff --no-index ruleset-before.json ruleset-after.json` changes only the
`required_status_checks` list and drops the read-only keys (`id`, `_links`, the dates).
Commit neither file.

## 3. Write it

```bash
gh api --method PUT "repos/$repo/rulesets/$id" --input ruleset-after.json > /dev/null
```

**Check:** this prints each name in `required-checks`, and nothing else:

```bash
gh api "repos/$repo/rulesets/$id" \
  --jq '.rules[] | select(.type == "required_status_checks")
        | .parameters.required_status_checks[].context'
```

## 4. Watch one pull request pass

**Check:** on the sync's pull request, or the next one, `gh pr checks <number>` lists every
required name as `pass`, and none as `expected`. A name left `expected` is a check no workflow reports:
correct `required-checks` and run steps 2 and 3 again.

Delete `ruleset-before.json` and `ruleset-after.json` once this check passes.

## Undo

Put the saved ruleset back, with its read-only keys dropped as in step 2:

```bash
uv run python -c 'import json, sys; r = json.load(open(sys.argv[1])); print(json.dumps({k: r[k] for k in ("name", "target", "enforcement", "conditions", "rules", "bypass_actors") if k in r}))' ruleset-before.json > ruleset-undo.json
gh api --method PUT "repos/$repo/rulesets/$id" --input ruleset-undo.json > /dev/null
```

**Check:** the step 3 check prints the names `ruleset-before.json` holds.
