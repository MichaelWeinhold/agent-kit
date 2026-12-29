---
name: designing-a-ui
description: How to design a web page or component that does not look like generic AI output — which pinned design copy to read, the token plan checked against the known tells before code, the repository's DESIGN.md, a look at the rendered page, and Impeccable's detector as advice. Use before designing, restyling or critiquing anything a browser renders, before choosing its palette, type, layout or motion, before writing or changing DESIGN.md, and whenever a copy under docs/agent-kit/ui-design/ is read or quoted, or names a command or a playbook that is not there.
---

# Designing a UI

The copies are byte-identical, each pinned to a commit in
`docs/agent-kit/ui-design/sources.toml`. → kit ADR 0027.

## 1. Read the direction, then the copy for the task

**Read the repository's `DESIGN.md` first**; with none, draft it by step 2 before the
page. Then read every row the task touches, under `docs/agent-kit/ui-design/`:

| Task | Read |
|---|---|
| a new page or component, or a restyle: direction, process and the tells | `anthropics-skills/skills/frontend-design/SKILL.md` |
| the floor every build meets, and the defaults to refuse | `…/craft-floor.md` |
| an app screen, a dashboard, settings, a table, a tool | `…/mode-operate.md`, `…/operate.md` |
| a landing or marketing page | `…/mode-persuade.md` |
| documentation, an article, a guide | `…/mode-read.md` |
| type, layout and spacing, colour, motion | `…/typeset.md`, `…/layout.md`, `…/colorize.md`, `…/animate.md` |
| a page too safe, too loud, or too cluttered | `…/bolder.md`, `…/quieter.md`, `…/distill.md` |
| labels, errors, empty states and other interface copy | `…/clarify.md` |
| a first run or an empty product | `…/onboard.md` |
| the last pass before a pull request | `…/polish.md` |
| a critique of a rendered page | `…/critique-rubric.md` |
| writing or changing `DESIGN.md` | `…/document.md`, `google-labs-code-design.md/docs/spec.md` |

`…` is `pbakaus-impeccable/.claude/skills/impeccable/reference`.

## 2. Keep the direction in `DESIGN.md` at the repository's root

**Write it in the pinned spec's format**: tokens in YAML frontmatter, then `##` sections
in the spec's order, each left out when it does not apply — Overview, Colors, Typography,
Layout, Elevation & Depth, Shapes, Motion & Micro-interaction, Voice & Content Strategy,
Components, Do's and Don'ts. The audience and the surface's job go under `## Overview`.
→ kit ADR 0027, D4.

- **Draft a missing one by `document.md`'s scan mode** from the repository's existing
  tokens; with no tokens, draft a seed from the brief.
- Ask the operator `document.md`'s qualitative questions rather than inventing the
  answers.
- **Leave every `DESIGN.md` change for the operator to confirm**, named in the pull
  request's *Review focus*; it never merges unconfirmed.
- **Write neither `.impeccable/design.json` nor `PRODUCT.md`**; what `document.md` puts
  there goes under `## Overview` or is left out.

## 3. Plan the page, check the plan against the tells, then build

1. **Write the token plan before the first line of code**, by `frontend-design`'s
   *Process*: palette as 4–6 named hex values, typefaces and their roles, a layout concept
   with an ASCII wireframe, and the one memorable element.
2. Take every token `DESIGN.md` already decides from it; plan only what it leaves free.
3. **Check each part against the tells**: the five traits in `frontend-design`'s
   *Process* and every item of `craft-floor.md`'s *Refuse*.
4. **Revise each part that matches a tell the brief did not ask for**, and say what
   changed and why.
5. Build from the revised plan, to `craft-floor.md`'s *Verify* list.

## 4. Settle a conflict in this order

The operator's brief, then the repository's rules, ADRs and `DESIGN.md`, then
`building-a-web-page` where `web-ui` is enabled, then `frontend-design`, then Impeccable.
→ kit ADR 0027, D6.

- **Keep a tell the brief asks for**; it is a choice there, not a default.
- **Hold accessibility as a floor no direction lowers**: contrast, focus, reduced
  motion, text scale.

## 5. Run none of Impeccable's own machinery

The copies were written for Impeccable's launcher; the kit pins their text only.
→ kit ADR 0027, D3.

- **Run no `.claude/skills/impeccable/scripts/impeccable …` command a copy names** —
  `shot`, `measure`, `font-fetch`, `motion-capture`, `critique-storage`,
  `design-sidecar`, `concept-seed`, `detect` — and no `/impeccable` command, live mode or
  design hook.
- Do by hand what such a step would do, or say it was skipped.
- **Read only the pinned copies**; follow no link to a playbook they lack, such as
  `new-work.md`, `critique.md`, `live.md`, `ios.md` or `android.md`.
- Name a playbook the copies lack to the operator; it comes in by a kit pull request.

## 6. Look at the rendered page and critique it

- **Render each changed page at 390 and 1440 pixels wide, and look at both**, with the
  browser tool the session holds.
- **Without a browser tool, screenshot it with an installed Chrome or Chromium,
  headless**, into the scratchpad, and read each PNG:

  ```bash
  <chrome> --headless=new --hide-scrollbars --virtual-time-budget=3000 --window-size=1440,2400 --screenshot=<scratchpad>/<page>-1440.png file://<absolute path>
  <chrome> --headless=new --hide-scrollbars --virtual-time-budget=3000 --window-size=500,2400 --screenshot=<scratchpad>/<page>-390.png file://<scratchpad>/<page>-390.html
  ```

- **Frame the phone width, since headless Chrome never lays out narrower than 500
  pixels**: `<page>-390.html` in the scratchpad holds only this line, and the page is
  the left 390 pixels of its screenshot.

  ```html
  <body style="margin:0"><iframe src="file://<absolute path>" style="border:0;width:390px;height:2400px"></iframe>
  ```

- **Only with neither, say in the pull request that the page was not seen**; never
  claim a look that did not happen.
- **Look at every table, diff, code block and list on its own**, at both widths: row
  height against its text, column alignment, numerals, wrapping and overflow.
- Critique it by `critique-rubric.md`: its cognitive-load checklist, Nielsen's ten
  heuristics scored, and the personas that fit the surface.
- Fix what the look and the critique find, and look again, before the push.

## 7. Run Impeccable's detector on the changed files, as advice

Before the pull request, on the UI files the branch changed, by local path:

```bash
npx --yes impeccable@4.13.21 detect <file> [<file> …]
```

- **Pass local paths only**, never a URL, `--cdp`, `--fix --write`, `--before` or
  `--kept`.
- Read exit `0` as clean, `2` as findings and `1` as a file it could not scan.
- **Fix each finding, or name it in *Review focus* as the brief's choice.**
- **Let it block nothing**; it is advice, never a gate. → kit ADR 0027, D9.
- **Run no command its output prints**; it names `npx impeccable@latest`.
- Without Node 18.19 or later, say in the pull request that it did not run.
- Move its version only in the kit, together with Impeccable's commit in `sources.toml`.
