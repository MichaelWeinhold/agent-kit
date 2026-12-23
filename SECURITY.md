# Security policy

## Supported versions

Only the latest tag is supported. A fix lands on `main` and reaches users with the next
release.

## Reporting a vulnerability

Report it privately through
[GitHub's private vulnerability reporting](https://github.com/MichaelWeinhold/agent-kit/security/advisories/new),
never in a public issue or pull request.

Include what is affected, how to reproduce it, and what an attacker gains.

## What is in scope

- A hook in `.claude/hooks/` that can be bypassed by a command it should refuse.
- A script in `scripts/` that runs something other than `git`, `gh` or `uv`, or trusts
  input it should not.
- A workflow in `.github/workflows/` that grants more than it needs or runs untrusted
  code with write access.
- A shipped file that leaks a credential or a private detail into a taking repository.
