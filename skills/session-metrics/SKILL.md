---
name: session-metrics
description: Measure a project's Claude Code sessions from their local transcripts — estimated cost and tokens per merged PR by role and model, review rounds, human messages, active and paused time, usage-limit hits and fixed context per call. Use to take a baseline before a configuration change (skills, models, review gate, connectors) and to compare after it, or when asked how much a repo's agent work costs or where the tokens go.
model: sonnet
---

# Session metrics

Measures before/after a configuration change, so a change is kept only when it pays off.

## Run

```bash
python3 ~/.claude/skills/session-metrics/scripts/session_metrics.py \
  ~/.claude/projects/<project> [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--repo owner/name] [--json]
```

`<project>` is the repo's absolute path with every `/` and `.` replaced by `-` (e.g.
`/Users/me/Code/app` → `-Users-me-Code-app`). Pass the worktree folders of the same repo too
(`-Users-me-Code-app--claude-worktrees-*`) to count their sessions, each as its own argument (in
zsh, an unquoted variable holding several paths is passed as one; a missing folder is an error).

## Read the result

- **Cost is estimated** (list prices in the script, with each model's cache-read rate); everything else is measured
  from the transcripts. Say so when quoting figures.
- **Models and versions**: the models of each role group and the Claude Code versions inside the
  window. `⚠ Model changed inside the window` (also printed to stderr) means a group used two
  models of one family: don't credit the whole difference to the configuration change.
- **Roles** come from each subagent's `Agent` description (`Work-queue orchestrator…`,
  `Implement…`, `Code review…`, `Fix…`, `Checkpoint…`); a subagent without a description counts
  towards its parent's role. `main` is the session the user typed in: since ADR 0008 the work queue
  orchestrates in the `orchestrator` subagent, so `main` holds the launch, the report's hand-back
  and whatever the user discusses in that session afterwards.
- **Window**: only events dated inside `--since`/`--until` count, so a session that spans the
  window's edge contributes only its work inside it.
- **Quality**: review rounds per PR count each code-review spawn not started by another reviewer
  (whether the queue's main session or its orchestrator launched it); "clean at first review" is a
  PR with one round and no fix subagent. Defects that escape review (bugs filed later, reverts) are
  not in the transcripts: check them with `gh` over the same window.
- **Merged PRs** come from GitHub when `--repo` is given (`gh pr list --state merged` over the
  window), so owner merges count and PRs opened by bots (Dependabot) don't; without it, only the
  merges agents ran in the transcripts.
- **PRs that reached the owner** (only with `--repo`, read with `gh api`): merged PRs the work queue
  escalated to `ready-for-human` while open, plus PRs opened in the window and still open at its
  end, per merged PR. Owner merges are not measurable from GitHub (the queue merges with the
  owner's login); method and limits in `docs/efficiency.md`.
- **Active time** adds gaps of up to 15 minutes between events; longer gaps are paused (waiting for
  the user, usage limits).

## What the owner's messages ask for

`scripts/owner_messages.py` counts the owner's messages per merged PR by category (R1 decisions, R5
confirmations, pivots, merges and reviews, fix requests, other) and lists requests repeated across
sessions as skill/rule candidates. Same arguments as above plus `--repo` or `--merged N`; rules and
reading in `references/owner-messages.md`.

## Record a window (this repo's efficiency log)

Only for **public** repos: the row is published. Append it and re-render the pages:

```bash
python3 ~/.claude/skills/session-metrics/scripts/session_metrics.py ~/.claude/projects/<project> \
  --since YYYY-MM-DD --until YYYY-MM-DD --record ~/.claude/docs/efficiency.csv \
  --repo <owner>/<name> --change "<the change this window measures>" --issue <n> \
  [--note "<what a reader needs to interpret the window>"]
python3 ~/.claude/skills/session-metrics/scripts/efficiency.py
```

`--issue` is the claude-config issue that tracks the change; the pages link the change to it.
`--note` is shown under the latest window and in the history: use it when something other than the
change moved the figures (a harder ticket mix, a cost the change can't be isolated from). Record the
window anyway, with its note; don't wait for a cleaner one.
`--record` refuses a window with no merged PRs. The Docs check fails if the README or
`docs/efficiency.md` no longer matches the CSV.

## Compare before and after

1. Take the baseline over a window of at least 10 merged PRs and record it with its date range.
2. Make one change at a time; run comparable work (same repo, similar tickets) for another ≥ 10
   merged PRs.
3. Keep the change when cost per merged PR falls and review rounds, human messages per PR and
   escaped defects do not rise. Tickets vary a lot: for a close call, confirm in the workflow
   sandbox with the affected skill's `evals/scenarios.md`.

Tests: `python3 -m unittest discover -s skills/session-metrics/tests`.
