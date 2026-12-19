# The `production` branch and the release rulesets

`production` takes `main` by a merge-commit pull request, and every push to it is tagged by
`production.yml`. Its ruleset holds the promotion to that one path, and a tag ruleset
keeps every `v*` tag where it was cut. In this repository alone; a repository that takes
the kit makes none of this. → ADR 0008, D2; ADR 0019, D6; ADR 0010.

Run each block from a clone of this repository.

```bash
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
```

## 1. Create `production` at `v0.2.0`

```bash
sha=$(gh api "repos/$repo/git/ref/tags/v0.2.0" --jq .object.sha)
sha=$(gh api "repos/$repo/git/tags/$sha" --jq .object.sha)
gh api --method POST "repos/$repo/git/refs" -f ref=refs/heads/production -f sha="$sha" > /dev/null
```

The second lookup peels the annotated tag to its commit.

**Check:** `git ls-remote origin production 'v0.2.0^{}'` prints one commit twice.

## 2. Protect `production`

The checks are `main`'s, but **not strict**: a promotion's merge commit never reaches
`main`, so `main` is always behind `production` and a strict check would never let it in.

```bash
cat > production-ruleset.json <<'JSON'
{
  "name": "production",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["refs/heads/production"], "exclude": []}},
  "bypass_actors": [],
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": true,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": true,
      "allowed_merge_methods": ["merge"]}},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": false,
      "do_not_enforce_on_create": false,
      "required_status_checks": [
        {"context": "checks / check", "integration_id": 15368},
        {"context": "checks / secrets", "integration_id": 15368},
        {"context": "kit / closing-references", "integration_id": 15368},
        {"context": "kit / dependencies", "integration_id": 15368},
        {"context": "kit / bug-test", "integration_id": 15368}]}}
  ]
}
JSON
gh api --method POST "repos/$repo/rulesets" --input production-ruleset.json --jq .id
```

`15368` is the GitHub Actions app, so only a workflow run can satisfy a required check.
Keep the list equal to `main`'s, which `manual-steps/ruleset.md` changes.

**Check:** `git push origin main:production` from a clone is refused, and
`gh api "repos/$repo/rulesets/<id>" --jq '.rules[].type'` prints the four types above.

## 3. Keep every `v*` tag where it was cut

```bash
cat > tag-ruleset.json <<'JSON'
{
  "name": "release tags",
  "target": "tag",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["refs/tags/v*"], "exclude": []}},
  "bypass_actors": [],
  "rules": [{"type": "update"}, {"type": "deletion"}]
}
JSON
gh api --method POST "repos/$repo/rulesets" --input tag-ruleset.json --jq .id
```

Creation stays open to the `tag` job and the operator. → ADR 0019, D6.

**Check:** `git push --delete origin v0.1.0` is refused.

Delete both JSON files once every check passes; commit neither.

## Undo

```bash
gh api "repos/$repo/rulesets" --jq '.[] | [.id, .name, .target] | @tsv'
gh api --method DELETE "repos/$repo/rulesets/<id of production or release tags>"
gh api --method DELETE "repos/$repo/git/refs/heads/production"
```

Delete the branch only after its ruleset, which forbids deletion.

**Check:** the first command lists neither ruleset, and `git ls-remote origin production`
prints nothing.
