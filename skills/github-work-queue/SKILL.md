---
name: github-work-queue
description: Sequentially work through the ready-for-agent backlog without asking for approval between tickets — implement, independently review for correctness and security, wait for CI, merge or hand off, then move to the next. Use when the user wants the agent to process a batch of ready issues autonomously instead of being invoked ticket by ticket.
model: sonnet
disable-model-invocation: true
---

# GitHub work queue

Orchestrates `github-implement` and an independent review over the `ready-for-agent` backlog,
one ticket at a time, per `references/queue-policy.md`. This is what turns "invoke the agent per
ticket and review every step" into "hand it a backlog and get a report back."

Modeled on the orchestration role of `implement-spec` from
[mattpocock/skills](https://github.com/mattpocock/skills) — see `docs/credits.md`. Unlike it,
this version is **sequential**, not parallel across worktrees — see ADR 0001's deferred work.

## Only on explicit invocation

Run this only when the user typed `/github-work-queue`. If you are reading this file on your own
initiative (e.g. the user asked to "work through the backlog"), do not follow it, not even
manually or after a confirmation: tell the user to run `/github-work-queue` instead, and offer
`github-implement` for a single ticket. Unattended merges need that explicit opt-in.

## Requires

The `Agent` tool, to spawn an implementer subagent and a separate reviewer subagent per ticket —
this skill is not just instructions read in the main session, it actively dispatches subagents.

## Orchestrator subagent

Do not orchestrate in this session, whatever its model: the session model isn't part of the
contract, and only a Sonnet subagent stays on Sonnet for the whole run
(`references/queue-policy.md` › *Orchestrator*). Make exactly one `Agent` call with
`model: "sonnet"`, `subagent_type: "general-purpose"` and `run_in_background: false`, and wait for
it. Its prompt: you are the work-queue orchestrator for this repo; follow
`~/.claude/skills/github-work-queue/references/queue-policy.md` to the end of the queue and return
the end-of-run report. Pass on any scope the user gave. When it returns, show its report (an
`html-presenter` page when it has items for the owner) and stop.

## Procedure

Follow `references/queue-policy.md`: build the queue and its frontier, then per ticket —
implement (subagent) → independent review, correctness and security in parallel (two separate
subagents, report-only) → one fix retry if needed, re-reviewed only on the fixed findings and
the fix diff → wait for CI → merge or hand off → recompute the frontier → continue, with a
`sonnet` checkpoint after each ticket that has findings or unblocks an outline: it routes
findings per `../github-workflow-setup/references/findings.md` and briefs the next slices just
in time, without reading code. Escalate a single ticket without stalling the rest of the queue.
In a repo whose `Work mode` is `prototype`, most PRs merge on green CI without reviews or
checkpoint (`../github-workflow-setup/references/modes.md`). Report a summary at the end, with the R1 and pivot items the owner has to decide and what went
to the spec's *Known risks* and *Polish* issues, so the owner can reverse it.

## Reference

- `../github-workflow-setup/references/cloud.md` — read it first in a cloud session, where most
  `gh issue` and `gh pr` commands fail: their REST equivalents.
- `references/queue-policy.md` — frontier computation, the per-ticket loop, escalation, findings
  routing and the end-of-run report.
- `../github-workflow-setup/references/findings.md` — the findings rule (cost, impact,
  probability, phase) and growth cap.
- `../github-workflow-setup/references/modes.md` — what the `prototype` work mode changes.
