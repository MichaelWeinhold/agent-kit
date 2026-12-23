# Contributing

Thank you for looking. agent-kit is worked by the same workflow it ships, so a
contribution follows the rules every agent here follows.

## Before you start

- **Open an issue first**, in the shape of `.github/ISSUE_TEMPLATE/task.md`.
- **Read `AGENTS.md`**: it is the whole rule set, and it is short.
- **Read the ADR** in `docs/adr/` for any decision your change would revisit.

## Making the change

- Work on a branch named `<type>/<shortname>`, by
  [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) types.
- Keep each commit to one line: `<type>(#<issue>): <what is true once it is done>`.
- Write Python 3.12 with the standard library alone, typed for `mypy --strict`.
- Run every check before you push:

  ```bash
  uv sync
  uv run python scripts/run_checks.py .
  ```

## The pull request

- Fill `.github/pull_request_template.md`, and close only the issue it implements.
- A fix for a bug changes a test, or says why it cannot.
- A new package answers the six questions of ADR 0009 in the description.
- Every required check is green before a merge, which is squash or rebase only.

## Reporting a vulnerability

Report it privately, as [`SECURITY.md`](SECURITY.md) describes, never in a public issue.
