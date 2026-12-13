# Writing an issue or pull request body

**Fill the template; never write a body from scratch.** → issue 37.

| Body | Template | Passed by |
|---|---|---|
| an issue | `.github/ISSUE_TEMPLATE/task.md` | `gh issue edit <n> --body-file`, `gh issue create --body-file` |
| a pull request | `.github/pull_request_template.md` | `gh pr create --body-file` |

Copy it into the scratchpad, the issue template without its frontmatter, and fill the copy:

```bash
sed '1,/^---$/d' .github/ISSUE_TEMPLATE/task.md > <scratchpad>/issue-<n>.md
cp .github/pull_request_template.md <scratchpad>/pr-<n>.md
```

## Both

- **The first sentence reads alone**, as a title would.
- **One line per bullet**, and about five bullets a section at most.
- **Leave out a line or section with nothing to say**, heading and all; never write `N/A`.
- **Replace every `<…>` placeholder**; none reaches GitHub.
- **Fold anything longer than a screen** — a table, a log, a file list — into
  `<details>`.
- Keep the template's order. Add a section only where a gate asks for it:
  `## Dependency: <name>`, or a `No reproduction: <why>` line.

## An issue

- **Never leave out *Done when* or *Original request*.**
- Keep the `Implements ADR` line only on an issue that carries out an accepted decision,
  since the umbrella audit reads it there.
- Add every later word of the operator inside the same `<details>`, verbatim and dated.

## A pull request

- **Link the issue; never restate it.** The summary carries only the why the diff needs.
- The first line is `Closes #<n>` for the branch's own issue, `Part of #<n>` when the merge
  does not finish it, and `answers issue <n>` on an ADR's pull request.
- *Verified* names what was run, never "tests pass" alone.
