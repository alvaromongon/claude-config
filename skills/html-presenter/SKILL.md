---
name: html-presenter
description: Present decisions, options, interview rounds, audits and long reports to the owner as one self-contained HTML page (light/dark, no dependencies) with short IDs to answer in chat, instead of long chat text. Use at a decision or review moment of an interactive session — a spec draft or interview round, a refinement quiz, triage proposals, an ADR analysis, an audit — or when the owner asks for a page. Not for short answers, code to copy, anything another agent, tool or CI reads, or inside subagents and forked skills.
---

# HTML presenter

## When

Only in the main, interactive session, for output the owner reads in full and answers: options
to choose, two or more open questions, an audit, a long report. Never when
`references/when-not.md` applies; then answer in chat as usual. A repo whose `CLAUDE.md` says
`Presentation: chat` opts out.

## Write the page

1. Copy `templates/report.html` and fill every `<!-- … -->`; drop the sections that don't apply,
   keep the order of the rest (the decision method of the global `CLAUDE.md`): conclusion, why
   it matters, context, options (cards, one marked recommended), decision and what we give up,
   open questions, acceptance criteria, next steps.
   When the subject is a flow, a state machine or how components connect, open *Context* with an
   inline `<svg>` diagram before the prose: a `viewBox`, `max-width:100%`, and colours only through
   `var(--…)` in `style` or CSS, never hard-coded, so it reads in light and dark.
2. **IDs**: options `A`, `B`…; questions `Q1`…; acceptance criteria `AC1`…; findings `C1`…;
   slices `S1`…; issues `#n`. Each question lists its choices with the recommended one first and
   flagged, so "yes" accepts every recommendation and the owner names only what they change
   (`B, Q2: b`). A question asked owner-first (no guess shown) has no recommended choice.
3. Prose in the owner's language and normal register: a chat style plugin (e.g. caveman) governs
   the chat line, not the page. Label every figure measured or estimated.
4. Save to `<repo>/.copilot/reports/YYYYMMDD-HHMM-<slug>.html`, adding `.copilot/` to
   `.git/info/exclude` if missing (never to `.gitignore`). Inside `~/.claude` use the session's
   scratchpad instead: that repo versions nothing outside its whitelist.

## Open it

In order: the app's built-in browser pane; VS Code's Simple Browser; `open` (macOS), `xdg-open`
(Linux) or `start` (Windows); otherwise print the path as a link. Then one chat line: the path,
the conclusion, and how to answer. If no file can be written, answer in chat and say so.

## GitHub

Issue and PR bodies stay Markdown, enriched only as `references/github-html.md` allows.

## Reference

- `templates/report.html` — the page skeleton (styles, theme toggle, reply builder).
- `references/when-not.md` — where a page must never be used.
- `references/github-html.md` — HTML inside issue and PR bodies.
