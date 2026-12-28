# 27. The kit ships UI design as its own module of pinned copies and a skill that keeps a DESIGN.md

- **Status:** Proposed
- **Date:** 2026-12-28
- **Issue:** #211

In the context of `web-ui`, which teaches an agent to build a correct page but not a
distinct one, and three repositories that render HTML with no design guidance at all,
facing pages that come out in the defaults every model reaches for, we decided for a
`ui-design` module of its own holding pinned copies of Anthropic's `frontend-design`,
seventeen of Impeccable's playbooks and Google's `DESIGN.md` format, a `designing-a-ui`
skill the kit writes over them, and one `DESIGN.md` per repository, and against design
guidance inside `web-ui`, Impeccable, Taste Skill or UI/UX Pro Max as they install, and a
detector as a gate, to achieve a plan checked against the known tells before code and a
direction that survives between sessions, accepting about 184 kB of outside Markdown, a
fast-moving pin, an alpha format, and a judgement no check can fully make.

## Context

- **Kit ADR 0022 lists front-end design as a module of its own**, beside UI and Firebase.
- **`web-ui` holds correctness, not direction**: HTML, CSS, accessibility, colour and
  type mechanics, and Vercel's review (kit ADR 0024, D1).
- **Three taking repositories render HTML**: two frontends on Tailwind 4 with shadcn, one
  on Svelte and one on React, and one Rust repository with four HTML pages. None holds a
  design rule, a `DESIGN.md` or a `PRODUCT.md`; read in their clones on 2026-12-28.
- **Anthropic's `frontend-design` is one 9,390-byte `SKILL.md`** under Apache-2.0 that
  runs nothing. It names the current tells by value, such as a cream page near `#F4F1EA`
  with a terracotta accent, eyebrow labels and `01 / 02` markers. Last changed 2026-09-03.
- **Impeccable holds 44 reference playbooks** under Apache-2.0, at version 4.13.21. Its
  entry `SKILL.md` runs its own launcher first, which downloads a checksummed engine
  binary into `~/.impeccable/bin/` and calls `node`, `npx` and `curl`.
- **Impeccable took 2,193 commits in the 30 days to 2026-12-28, on every day of them**;
  `modern-web-guidance` changed on 3 of those days, and Vercel's guidelines on 1 day in
  the last 90.
- **23 of Impeccable's playbooks name no launcher command**, and twelve more name one or
  two. The seventeen this ADR takes name eleven between them: screenshots, a font fetch,
  its detector, a motion capture and its own state files.
- **Impeccable's `document` playbook writes `DESIGN.md` in Google's format**, and Google's
  Stitch reads the same file; the format's own `spec.md` marks itself `version: alpha`.
- **Taste Skill's `SKILL.md` installs a Claude `Stop` hook running `node`** and builds
  pages through six Node scripts; its folder holds 3,531 files and 117 MB.
- **UI/UX Pro Max is a Python search over CSV tables** of styles, palettes and fonts; its
  top priorities are accessibility, touch and performance, which `web-ui` already holds.

## Decision

### D1 — Design ships as the `ui-design` module, beside `web-ui`

A repository enables each on its own, by kit ADR 0022, D3. Taste ages with every model
generation and its sources change daily, where correctness changes a few times a month;
apart, each pin moves at its own pace and a repository bound to an outside brand takes
`web-ui` alone.

### D2 — The module pins three sources as copies in `docs/agent-kit/ui-design/`

| Source | Files | Commit |
|---|---|---|
| `anthropics/skills` | `skills/frontend-design/SKILL.md` and its `LICENSE.txt` | `719bc4d` |
| `pbakaus/impeccable` | `.claude/skills/impeccable/reference/` `craft-floor`, `critique-rubric`, `typeset`, `layout`, `colorize`, `animate`, `bolder`, `quieter`, `distill`, `clarify`, `polish`, `onboard`, `operate`, `mode-operate`, `mode-persuade`, `mode-read` and `document`, with `LICENSE` and `NOTICE.md` | `4216d6b` |
| `google-labs-code/design.md` | `docs/spec.md` and `LICENSE` | `326ec86` |

They are 23 files and 184,332 bytes, landing byte-identical by kit ADR 0024, D3, with
their pins moved by its D6. Anthropic's skill sets the direction for new work,
Impeccable's playbooks refine what exists, and the spec gives the direction file one
shape.

### D3 — The kit writes one skill, `designing-a-ui`, over the copies

Its description loads it before a page or component is designed, restyled or critiqued.
It names the copy to read per task, and runs none of a copy's launcher commands, hooks,
live mode or `/impeccable` hand-offs. A copy read as reference passes no wording check
and loads as nobody's instructions, where a copied skill would do both.

### D4 — Each repository keeps its design direction in one `DESIGN.md` at its root

It follows the pinned spec: tokens in YAML, then its sections in the spec's order, with
the audience and the surface's job under `## Overview`. The skill drafts it from the
repository's existing tokens by `document`, and the operator confirms it before it
merges. A direction written once holds across sessions, where a session alone forgets it.

### D5 — The skill plans before code, checks the plan against the tells, and looks at the result

It writes a token plan of palette, type, layout and one memorable element, revises any
part that matches a tell in `frontend-design` or `craft-floor`, builds, then looks at the
rendered page by whatever browser the session holds and critiques it by
`critique-rubric`. Without a browser it says the page was not seen. A tell is easier to
remove from a plan than from a page.

### D6 — The brief and the repository win, then correctness, then Anthropic, then Impeccable

The operator's brief and the repository's rules, ADRs and `DESIGN.md` come first, then
`building-a-web-page` where `web-ui` is enabled, then `frontend-design`, then Impeccable.
A tell the brief asks for stays, and accessibility is a floor no direction lowers.

### D7 — The skill is tested by evals against no skill, and by one brief judged by eye

At least three cases in `modules/ui-design/` run by `skill-creator` against the same
prompts without the skill, both pass rates in the pull request. The same pull request
shows one brief rendered with and without the skill, for the operator to judge. Graders
read a plan; whether a page looks generic is a judgement only a person makes.

### D8 — Each frontend repository enables `ui-design` and writes its `DESIGN.md` on the operator's word

The base repository first, then the React repository, each in its own issue there.

## Rejected alternatives

| Option | Why not | Reopens if |
|---|---|---|
| Design guidance inside `web-ui` | one pin would carry a daily-moving source and a monthly one, and a repository bound to an outside brand could not take correctness alone | no repository enables one module without the other, and neither design source has moved in a year |
| Impeccable as it installs, by `npx impeccable install` | it downloads an engine binary and an npm installer the kit never reads, and writes into every harness's folder | it ships an offline install pinned by version that a lock can hold |
| Impeccable's 63-rule detector as a check | it needs Node and the engine binary in each repository, a package under kit ADR 0009 | the operator wants a mechanical gate on the tells, then as a `uv run` Tooling line by kit ADR 0026 |
| Taste Skill | its pages come from Node scripts and a `Stop` hook, 117 MB with its assets, built for marketing sites neither frontend is | a repository builds a marketing site |
| UI/UX Pro Max | a search over tables picks a style by product type, and its rules repeat `web-ui` | a repository needs a design system chosen with no direction at all |
| Anthropic's `frontend-design` alone | it guides new work and says little about refining an existing page, which both frontends are | Impeccable's playbooks go stale or come to need its launcher |
| Impeccable alone | its entry point needs the launcher, and Anthropic's list of tells tracks its own models | Anthropic withdraws or stops updating the skill |
| A copied skill loaded as a skill | it fails the wording check, and outside text reads as the kit's own (kit ADR 0024) | a client loads a skill's reference only from inside its folder |
| `PRODUCT.md` beside `DESIGN.md`, as Impeccable splits them | two files for one direction, where the spec's `## Overview` holds the audience | a tool the repositories use reads `PRODUCT.md` |
| Each repository writes its own design guidance | none has any, and each would pin the same sources | only one repository renders a UI |

## Consequences

- **Good:** a page starts from a plan checked against the tells, and a direction kept in a
  file both Impeccable and Stitch read outlives the session.
- **Good:** no outside code runs; every copy is read and pinned.
- **Bad:** about 184 kB of outside Markdown the kit never reads.
- **Bad:** Impeccable changes daily, so its copies drift until a kit pull request moves
  them.
- **Bad:** the `DESIGN.md` format is alpha and may change shape under a pin move.
- **Bad:** the skill has to skip eleven launcher commands its copies name.
- **Bad:** the evals grade a plan, and a page's look still needs the operator's eye.

## Confirmation

- D1, D2: `agent-kit.toml`'s `[modules.ui-design]` table, and `agent_kit.py check`, which
  holds each copy to `docs/agent-kit/ui-design/sources.toml`.
- D3, D5, D6: `modules/ui-design/`'s `designing-a-ui` skill and its evals.
- D4, D8: each repository's `agent-kit.lock` and `DESIGN.md`.
- D7: the module's pull request, with both pass rates and the rendered pair.

## Follow-ups

Filed as sub-issues of issue 211 once this ADR is accepted:

1. The `ui-design` module ships the 23 copies at their pins, with the `designing-a-ui`
   skill, its evals and one rendered pair (D1–D3, D5–D7).
2. The base repository enables `ui-design` and writes its `DESIGN.md`, on the operator's
   word (D4, D8).
3. The React repository is offered `ui-design`, and writes its `DESIGN.md` (D4, D8).

## Sources

Read on 2026-12-28.

- Anthropic, [skills: `frontend-design`](https://github.com/anthropics/skills/tree/main/skills/frontend-design),
  `719bc4d`, last changed 2026-09-03, Apache-2.0.
- Paul Bakaus, [Impeccable](https://github.com/pbakaus/impeccable), `4216d6b`, version
  4.13.21, 2026-12-28, Apache-2.0.
- Google Labs, [DESIGN.md format](https://github.com/google-labs-code/design.md),
  `326ec86`, 2026-12-09, Apache-2.0.
- Leonxlnx, [Taste Skill](https://github.com/Leonxlnx/taste-skill), `033b4aa`,
  2026-12-25, MIT.
- Next Level Builder,
  [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), `336a501`,
  2026-12-27, MIT.
- Comparisons: [Rams](https://www.rams.ai/guides/claude-design-skills),
  [Velox](https://veloxthemes.com/blog/impeccable-vs-taste-skill),
  [Paralect](https://www.paralect.com/skills/top-design-skills),
  [codexdesign](https://codexdesign.io/guides/anti-ai-slop-design-skills).
- The three taking repositories' `package.json`, `.claude/` and `docs/adr/`.
