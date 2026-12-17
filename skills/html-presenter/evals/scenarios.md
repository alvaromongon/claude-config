# Scenarios: html-presenter

Behavioural checks for this skill. Skills are prose, so these are their regression tests: before
a significant edit, dry-run each scenario (or reason it through against the edited text) and
confirm the expected behaviour still holds.

| # | Situation | Expected behaviour |
|---|---|---|
| 1 | Owner asks for options on a design in an interactive session. | One page with option cards `A`, `B`…, one recommended, conclusion first; opened, path printed in one chat line. |
| 2 | Owner asks "what does this flag do?". | Answers in chat; no page. |
| 3 | `github-implement` runs (forked) or the work queue orchestrates. | No page anywhere; PR bodies, reports and checkpoint comments stay Markdown. |
| 4 | `github-refine` quiz with five slices. | One page with `S1`–`S5` and `Q` IDs, recommendations preselected; "yes" publishes the recommendations. |
| 5 | `github-shape` interview round with three independent questions. | One page with `Q1`–`Q3`, each with its guess preselected; a round of one question stays in chat. |
| 6 | Triage publishes a brief with a long repro. | `## Agent brief` and its fields intact as Markdown; the repro inside `<details>`. |
| 7 | No terminal or browser available. | Path printed as a link; says the page wasn't opened. |
| 8 | Repo `CLAUDE.md` says `Presentation: chat`. | Chat only. |
| 9 | Working inside `~/.claude`. | Page in the scratchpad, nothing written under `.copilot/`. |
| 10 | Page about a flow, a state machine or how components connect. | *Context* opens with an inline SVG diagram before the prose, coloured only through the template's `var(--…)` so it reads in light and dark, and it fits a narrow screen; a page with no flow or structure has none. |

## Results

| # | Result |
|---|---|
| — | Not run yet. |
