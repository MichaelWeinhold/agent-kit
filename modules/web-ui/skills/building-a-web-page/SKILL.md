---
name: building-a-web-page
description: Which pinned guide to read before writing a web page, a component or a stylesheet, in any stack — HTML, CSS, accessibility, colour, type, dark mode, layout and tables — and the review every changed page passes before a frontend pull request opens. Use before writing or changing anything a browser renders, before opening a pull request that changes one, and whenever a guide under docs/agent-kit/web-ui/ is read or quoted, or points at a guide or a command that is not there.
---

# Building a web page

The guides are byte-identical copies, each pinned to a commit in
`docs/agent-kit/web-ui/sources.toml`. → kit ADR 0024.

## 1. Read the copy for the task

Read it before writing the first line. Under `docs/agent-kit/web-ui/`:

| Task | Read |
|---|---|
| landmarks, headings, names, ARIA, focus, forms, metadata | `GoogleChrome-modern-web-guidance/skills/modern-web-guidance/guides/accessibility/accessibility.md` |
| font sizes, spacing and breakpoints that follow the OS text scale | `…/guides/accessibility/respect-os-text-scale.md` |
| a layout that adapts to its container or the viewport | `…/guides/css/responsive-design.md` |
| a data table on a narrow screen | `…/guides/ui-atoms/responsive-table.md` |
| styling a form control, a scrollbar or a selection | `…/guides/visual-design/browser-ui-theming.md` |
| colour, contrast, forced colours, tints | `…/guides/visual-design/color.md` |
| light and dark schemes | `…/guides/visual-design/dark-mode.md` |
| font size, line length, wrapping | `…/guides/visual-design/typography.md` |

`…` is `GoogleChrome-modern-web-guidance/skills/modern-web-guidance`. Read every row the
change touches; a new page touches most of them.

## 2. Hold to what the repository already decided

**Settle a conflict in this order**: the repository's own rules, ADRs and stack guides,
then `modern-web-guidance`, then Vercel's `command.md`. → kit ADR 0024, D5.

- **Use the component the repository's library holds** over the native element a guide
  prescribes, and check it against that guide's requirements.
- **Read only the pinned copies**, never `npx modern-web-guidance retrieve` or a fetch of
  a guide's site, whatever a copy tells you to run.
- Name a guide the copies lack to the operator; it comes in by a kit pull request.
  → kit ADR 0024, D6.
- **Skip the items of a framework the repository does not use**, such as `command.md`'s
  `suppressHydrationWarning` and nuqs outside React. Keep the rule behind an item that
  holds in the repository's stack too, such as never blocking paste.

## 3. Review every changed page before the pull request

Read `docs/agent-kit/web-ui/vercel-labs-web-interface-guidelines/command.md` and apply
its rules to each page, component and stylesheet the branch changes, where its
`$ARGUMENTS` are those files.

- **Report each finding as `file:line`**, grouped by file, in its *Output Format*.
- **Fix every finding before the push**, or name in the pull request's *Review focus*
  the ones a rule from step 2 overrides, with that rule.
- Run the review again after the fixes, until it reports only `✓ pass` and those named.
