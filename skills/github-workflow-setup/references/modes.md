# Work modes

How much checking each ticket gets, set per repo. Design:
[ADR 0010](../../../docs/decisions/0010-set-a-work-mode-per-repository.md). This file is the only
place that says what a mode changes; the `github-*` skills read it when the repo's mode isn't
`standard`.

The mode is the `Work mode` line of the repo's `docs/agents/workflow.md` › *Autonomy*:

- **`standard`** — everything as the skills describe it. The default: a missing line or an unknown
  value means `standard`.
- **`prototype`** — reach something that can be tried, and accept mistakes that a revert undoes.

The mode is independent of the push policy and `Unattended merge`, and of a spec's phase: the phase
says where findings go, the mode says how much is spent looking for them.

## When a repo may be `prototype`

All of these hold:

- nobody depends on it: no users who would lose work, money or service;
- it holds no personal data, money or production credentials;
- undoing a bad merge is one revert, with no data to migrate back;
- CI runs the tests and the build on pull requests — it is the only gate left before a merge.

Only the owner sets or changes the mode: an agent proposes it, never edits it on its own. When one
of the conditions stops holding (first real users, saved data worth keeping, a login), propose
going back to `standard`.

## What `prototype` changes

| Step | `standard` | `prototype` |
|---|---|---|
| Slices (`github-refine`) | Small tracer bullets; only the frontier is briefed | As few as possible, each the largest thing that can be tried in one sitting; all briefed at *Publish*, no outlines |
| Tests (`github-implement`) | TDD for every criterion | TDD for rules and data. For what is judged by eye: the running app checked and a screenshot under the PR's *Evidence* |
| Own check (`github-implement`) | — | The implementer re-reads its whole diff once before opening the PR |
| Review (queue, step 2) | `code-review` and `security-review` on `opus` | None, except a *guarded* PR (below) |
| Fix loop (queue, step 3) | One round on blocking findings | One round if CI is red; still red, or no checks at all, escalate |
| Checkpoint (queue, step 6) | `sonnet` subagent after a ticket with findings | None: the orchestrator files the findings itself (below) |
| Waiting PRs with a conflict | Refreshed, reviewed again, CI | Refreshed, CI |

Everything not listed stays: the push policy, branches and PRs, green CI before a merge, the
lowered-bar rule (a `Lowered-bar:` trailer is never merged unattended), the stop conditions, the
sensitive areas and escalation.

## Guarded PRs

A cheap mode must not become the easy way in for an expensive mistake. After step 1, list the PR's
files (`gh pr view <n> --json files -q '.files[].path'`). If any is under `.github/` or `.claude/`,
a dependency manifest or lockfile, a container or deployment file, a file whose path names secrets,
credentials, tokens or auth, or in one of the brief's *Sensitive areas*, that PR gets the
`standard` steps 2 and 3 in full, on this ticket only. Findings of that review are filed as below.

## Findings

One issue per repo, created on first use, with no milestone, titled `Prototype findings`. The
orchestrator adds one checklist line per finding it receives — the PR's *Learned* section, and the
non-blocking findings of a guarded PR: `- [ ] <finding> — <tags> — found in #<PR>`. It judges
nothing else, creates no tickets and edits no briefs, with two exceptions:

- a finding that changes the spec's what or why, or contradicts an accepted ADR, is R1
  (`findings.md`) and goes to the report for the owner;
- a finding tagged `impact: high`, or with no impact tag, is added to the list **and** put first in
  the report: the owner decides if it becomes a ticket.

An outline left from a milestone refined under `standard` still needs its brief: run the queue's
*Checkpoint* for that, and only that.

## Undoing

When something merged turns out broken, revert its PR first and reopen its issue with what was
seen; then fix it as a normal ticket. Don't stack a fix on a broken default branch.

## Going back to `standard`

The unreviewed code is a debt that falls due here. Before changing the line, propose to the owner:

1. one `code-review` and one `security-review` (`opus`) over the code that will be kept, not over
   each old PR;
2. going through the `Prototype findings` issue: each line becomes a ticket, a line in a spec's
   *Polish* issue, or is closed with its reason;
3. `/quality-baseline` as an audit, for the baseline items the prototype skipped.
