# 19. The pipeline tags every green push to `main` with a version read from its commits

- **Status:** Proposed
- **Date:** 2026-12-19
- **Issue:** #66

In the context of a kit whose taking repositories pin a tag, facing 19 commits that
reached `main` in four days after the last hand-cut tag, one of them breaking, we decided
for a job in `main.yml` that tags each green push with the next version, read from the
Conventional Commits prefixes since the last tag by a standard-library script, and against
a release pull request, a label, a schedule and a maintained release action, to achieve a
tag that never lags `main` and needs no one to remember it, accepting a tag for every
merge, a version number that climbs fast, and a token that may write tags.

## Context

- **ADR 0008 rejected release automation** as "a tool and a token for a step one person
  does by hand", to reopen "if releases come often enough that a hand cut is skipped".
- **The hand cut is skipped**: `v0.1.0` and `v0.2.0` were cut on 2026-12-14, and 19
  commits reached `main` untagged by 2026-12-18, one marked breaking, `chore(#77)!`
  (`git log v0.2.0..origin/main`).
- **Every commit on `main` is one squash merge whose subject carries a Conventional
  Commits prefix**; the commit guard allows no body (`AGENTS.md`, *How work happens
  here*).
- **`scripts/agent_kit.py sync` refuses a kit checkout that is not at a tag**, unless
  `--untagged`, and writes the tag and its commit into the lock.
- **A tag or pull request made with `GITHUB_TOKEN` starts no other workflow**, except
  `workflow_dispatch` and `repository_dispatch` (GitHub Docs, *Triggering a workflow*).
- **A run that waits in a concurrency group is cancelled when a newer one joins it**, so
  `main.yml` may skip a push in a burst of merges (GitHub Docs, *Concurrency*).
- **The release-please action needs a personal access token for checks to run on its
  release pull request** (release-please-action README).
- **The one ruleset targets `refs/heads/main`**; nothing protects a tag
  (`gh api repos/<repo>/rulesets`, 2026-12-19).

## Decision

### D1 — Every push to `main` whose checks pass is tagged by the pipeline

A `tag` job in `main.yml` runs after the `checks` job and tags the commit it checked. The
tag then never lags `main`, and the rollout chooses which tag to take.

### D2 — The script counts every commit since the newest `v*` tag reachable from `main`

It tags nothing when that tag is already on the commit. A run cancelled in a burst, a red
run, or a tag cut by hand then loses no commit and doubles no tag.

### D3 — The version is read from the commit subjects since that tag

Before `1.0.0`, a `!` before the colon raises the minor version and anything else the
patch. From `1.0.0`, `!` raises the major, `feat` the minor, and anything else the patch.
`1.0.0` itself is cut by hand, on the operator's word. Every type raises at least the
patch, unlike Conventional Commits, because the kit's prose ships as much as its code;
before `1.0.0` the minor digit then says exactly that a taking repository must look.

### D4 — A standard-library script here does the work, shelling out to `git` alone

The script stays in this repository and is not shipped; the job gets `contents: write`
from `GITHUB_TOKEN` and the `checks` job keeps `contents: read`. No package or action
comes in, so kit ADR 0009, D1 asks nothing, and the branch ruleset is unchanged, since a
tag push updates no branch.

### D5 — The tag is annotated with the subjects of the commits it adds

No GitHub release is made. The rollout issue in a taking repository already lists
`git log <lock tag>..<tag>`, and the annotation holds the same list for anyone who reads
the tag alone.

### D6 — A tag ruleset keeps every `v*` tag where it was cut

It restricts updates and deletions of `refs/tags/v*`, with no bypass, and leaves creation
open to the job and the operator. A lock names a tag and its commit, so a moved tag would
make the two disagree. The ruleset is written down in `docs/manual-steps/`, in this
repository alone.

### D7 — The operator still starts the rollout, now on the newest tag by default

`rolling-out-a-release` takes the tag the operator names, or else the newest `v*` tag on
`origin/main`. ADR 0015's reasons for a rollout the operator starts are unchanged, and a
rollout started by each tag would open a pull request in every taking repository for
every merge here.

## Rejected alternatives

| Option | Why not | Reopens if |
|---|---|---|
| Keep the hand cut | it is already skipped: 19 commits in four days went untagged | merges here drop to a few a month |
| A release pull request, by release-please or by a script here | a pull request made with `GITHUB_TOKEN` runs no check, so the required checks never report without a personal access token; and each release still waits on a merge | a GitHub App with a token for this repository is installed anyway |
| A tag only when a pull request carries a `release` label | someone still has to remember, which is what failed | never |
| A tag on a schedule, weekly or daily | a fix waits for the schedule, and a second workflow is kept for it | per-merge tags pile up so that the rollout loses track of what changed |
| A tag only when a shipped file changed | what ships also covers the reusable workflows the callers pin, which `agent-kit.toml` does not list, so the script would guess | the rollout opens many pull requests that change nothing but the lock |
| Conventional Commits' bump as written: no tag for `docs`, `chore` and the rest | a `docs` change to `AGENTS.md` or a skill ships to every taking repository | never |
| `feat` raises the minor before `1.0.0` as well | the minor digit would no longer tell a breaking change from a new feature | the kit reaches `1.0.0` |
| semantic-release, python-semantic-release or a small tag action | a package or a third party's code with `contents: write` on a repository others pin, for what a short script does; the first is also Node | the version logic grows past what a short script holds |
| A GitHub release with generated notes | no one reads the Releases page; the rollout issue and the annotation carry the list | someone outside the operator's checkouts takes the kit; `gh release create --notes-from-tag` then builds it from the annotation |
| A tag ruleset restricting creation as well | only the operator and the pipeline can write here, and a bypass for Actions adds a setting to keep | another person gets write access |
| A rollout started by each tag | as ADR 0015 found, a token to every taking repository and a list of them; and now one pull request per merge in each | as ADR 0015's rows |

## Consequences

- **Good:** every green commit on `main` is a tag a taking repository can pin.
- **Good:** a breaking change shows in the version, before `1.0.0` too.
- **Good:** no package, action or personal access token comes in.
- **Bad:** about five tags a day at the present pace, most of which no repository takes.
- **Bad:** a merge that changes no shipped file still makes a release, whose rollout
  changes only the lock.
- **Bad:** the pipeline holds a token that writes tags, and a manual step sets up the tag
  ruleset.

## Confirmation

- D1, D2, D3, D4, D5: the `tag` job in `main.yml` and its script's tests; and
  `.claude/rules/pipeline.md`, *Releases*.
- D6: the manual-steps file for the tag ruleset.
- D7: `rolling-out-a-release`, step 1.

## Follow-ups

Filed as sub-issues of issue 66 once this ADR is accepted:

1. `feat`: a `tag` job in `main.yml` tags each green push by a standard-library script,
   and `.claude/rules/pipeline.md`, *Releases*, says so (D1–D5).
2. `chore`: a tag ruleset keeps every `v*` tag where it was cut, written down in
   `docs/manual-steps/` (D6).
3. `feat`: `rolling-out-a-release` takes the newest tag when the operator names none,
   with its evals run (D7).

## Sources

Read on 2026-12-19.

- GitHub Docs, [Triggering a workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow),
  *Triggering a workflow from a workflow*.
- GitHub Docs, [Control the concurrency of workflows and jobs](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).
- GitHub Docs, [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets).
- Google, [release-please-action](https://github.com/googleapis/release-please-action),
  README, v5.0.4 of 2026-12-18.
- [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/),
  *Summary*.
- [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html), item 4.
- GitHub CLI manual, [gh release create](https://cli.github.com/manual/gh_release_create).
