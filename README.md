# Claude Code configuration

**An engineering baseline and a GitHub-native agent workflow for Claude Code — measured, not
assumed.**

[![Docs](https://github.com/alvaromongon/claude-config/actions/workflows/docs.yml/badge.svg)](https://github.com/alvaromongon/claude-config/actions/workflows/docs.yml)

[Efficiency](#efficiency) · [Get started](#get-started) · [Skills](#skills) ·
[How it works](#how-it-works) · [Decisions](docs/decisions/README.md)

## What it is

- **A personal engineering baseline**: tests, CI gates, pre-push hook, rulesets, ADRs and Docker,
  following each language's official conventions — defined in
  [`common.md`](skills/quality-baseline/references/common.md), with everyday rules in
  [`CLAUDE.md`](CLAUDE.md).
- **Skills that apply it**: they set up or audit a repo, then run a loop on GitHub where ideas are
  shaped, reports triaged, specs refined into tickets, and tickets implemented, reviewed and merged
  — autonomously where a repo allows it.
- **Measured**: every change to this configuration is judged by what it does to cost and quality
  on real work, below.

This is the versioned part of `~/.claude`, so Claude Code loads it directly in every session;
everything else there (history, sessions, caches, `settings.json`) is private runtime state, kept
out by the whitelist in [`.gitignore`](.gitignore).

## Efficiency

Measured on real work in public repos from Claude Code's session transcripts; only aggregates are
published. History, method and how a window is recorded: [docs/efficiency.md](docs/efficiency.md).

<!-- efficiency:snapshot:start -->
Latest window: **[Scoped re-review](https://github.com/alvaromongon/claude-config/issues/13)** on `alvaromongon/finance-agent`, 2026-11-23 → 2026-12-13, 26 merged PRs (since the baseline).

**Note**: Easier ticket mix: 58% of PRs clean at first review (baseline 38%, previous window 10%) and 1.17 review rounds (1.86), so fewer fixes and re-reviews to scope. Cost per PR returned to the baseline level, but this window doesn't isolate what the scoped re-review saved per re-review. Escaped defects traced on 2026-12-19: none attributable to the change (#13).

| Metric | Latest | vs baseline |
|---|---|---|
| Cost per merged PR (estimated, list prices) | $7.70 | +2% |
| Owner messages per merged PR | 2.92 | −13% |
| PRs that reached the owner per merged PR | 0.15 | +87% |
| PRs clean at first review | 58% | +53% |
| Active agent minutes per merged PR | 26 | −13% |

```mermaid
---
config:
  xyChart:
    showDataLabel: true
---
xychart-beta
    title "Cost per merged PR (USD, estimated)"
    x-axis ["Baseline", "Orchestrator on Sonnet", "Scoped re-review"]
    y-axis 0 --> 16
    bar [7.58, 12.53, 7.70]
```

```mermaid
---
config:
  xyChart:
    showDataLabel: true
---
xychart-beta
    title "Owner messages per merged PR"
    x-axis ["Baseline", "Orchestrator on Sonnet", "Scoped re-review"]
    y-axis 0 --> 4
    bar [3.36, 3.42, 2.92]
```
<!-- efficiency:snapshot:end -->

## Get started

Requirements: Claude Code, the [GitHub CLI](https://cli.github.com/) authenticated with access to
the repo (`gh auth status`), and — for branch rulesets — a public repo or a paid GitHub plan.

```bash
git clone https://github.com/alvaromongon/claude-config.git /tmp/claude-config
cp -R /tmp/claude-config/. ~/.claude/
```

In Claude Code cloud sessions, load it with an environment
[setup script](skills/github-workflow-setup/references/cloud.md#loading-this-configuration) instead.

Then, in any repository:

1. **`/quality-baseline`** — detects what exists, agrees a plan with you, then scaffolds tests,
   CI, pre-push hook, rulesets, Docker, README, repo `CLAUDE.md` and `.claude/settings.json`.
2. **`/github-workflow-setup`** — creates the
   [labels](skills/github-workflow-setup/references/labels.md), `docs/agents/workflow.md`, the
   issue forms and the `needs-info-reply` workflow.
3. **Autonomy** — during step 2 you decide whether agents may push and merge in that repo; the
   answer is written to its `CLAUDE.md`, `.claude/settings.json` and `docs/agents/workflow.md`
   ([details](skills/github-workflow-setup/references/autonomy.md)). No policy means "ask before
   every push". There you also choose the
   [work mode](skills/github-workflow-setup/references/modes.md): `standard`, or a cheaper
   `prototype` for repos where a mistake costs nothing.

Re-run either skill at any time to audit the repo. In a repo that already has content both start
with an audit and change nothing before you agree the plan —
[adoption order](skills/quality-baseline/references/common.md#adopting-the-baseline-in-an-existing-repository).

## Skills

**Automatically** means Claude may start the skill when a request matches its `description`;
every skill can also be started with `/<name>`. **Manual only** skills start only from the slash
command.

| Skill | Use it to | Starts | Model |
|---|---|---|---|
| [`quality-baseline`](skills/quality-baseline/SKILL.md) | Set up or audit a repo against the baseline. | Automatically | `sonnet` |
| [`adr`](skills/adr/SKILL.md) | Write, propose, supersede or list architecture decisions (MADR 4.0). | Automatically | `opus` |
| [`github-workflow-setup`](skills/github-workflow-setup/SKILL.md) | Set up or audit a repo's issue workflow; explain the cycle. | Automatically | `sonnet` |
| [`github-shape`](skills/github-shape/SKILL.md) | Shape an idea into a `spec` issue with a success metric; close it checking the metric. | Automatically | `opus` |
| [`github-triage`](skills/github-triage/SKILL.md) | Classify incoming external issues and PRs. | Automatically | `sonnet` |
| [`github-refine`](skills/github-refine/SKILL.md) | Turn a spec into a milestone of tracer-bullet tickets; re-refine after a pivot. | Automatically | `opus`, effort high |
| [`github-implement`](skills/github-implement/SKILL.md) | Implement one `ready-for-agent` issue with TDD, up to an open PR. | Automatically | `sonnet` |
| [`github-work-queue`](skills/github-work-queue/SKILL.md) | Work through the `ready-for-agent` backlog unattended, merging where allowed. | **Manual only** | `sonnet`, whatever the session model; reviewers `opus` |
| [`session-metrics`](skills/session-metrics/SKILL.md) | Measure a repo's sessions: cost per merged PR, review rounds, owner messages, time. | Automatically | `sonnet` |
| [`html-presenter`](skills/html-presenter/SKILL.md) | Present decisions, questions and reports as one self-contained HTML page answered by IDs. | Automatically | session |
| [`check-upstream-skills`](skills/check-upstream-skills/SKILL.md) | Review upstream skill repos for improvements; check the model assignment. | **Manual only** | session |

The built-in `code-review` and `security-review` skills are the review gate of the work queue.
Models are family aliases assigned by role
([ADR 0003](docs/decisions/0003-assign-models-per-skill-by-role.md), reviewed in
[model-watch.md](docs/model-watch.md)).

## How it works

```mermaid
flowchart LR
  idea[Owner's idea] -->|github-shape| spec[spec issue]
  ext[External issue / PR] -->|github-triage| rfa
  spec -->|github-refine| rfa[ready-for-agent]
  spec -->|github-refine| rfh[ready-for-human]
  rfa -->|github-implement / github-work-queue| pr[PR → reviews → CI → merge]
  pr -->|escalation| rfh
  pr -->|milestone closed: metric checked| done[spec closed]
```

Labels, states, the per-ticket loop, findings and what each skill touches on GitHub:
[docs/workflow.md](docs/workflow.md).

## Learn more

| Document | What it covers |
|---|---|
| [docs/workflow.md](docs/workflow.md) | The GitHub workflow cycle in full. |
| [docs/efficiency.md](docs/efficiency.md) | Efficiency history, method and how a window is recorded. |
| [docs/decisions/](docs/decisions/README.md) | Architecture decisions (ADRs) for this repo. |
| [docs/maintaining.md](docs/maintaining.md) | Changing this repo: conventions, checks, overrides of the baseline, protection, next steps. |
| [docs/model-watch.md](docs/model-watch.md) · [docs/upstream-watch.md](docs/upstream-watch.md) | Reviews of the model assignment and of upstream skills. |
| [docs/credits.md](docs/credits.md) | Prior art the workflow skills are modeled on. |

## AI-assisted development

This repository is written with Claude Code, following the same working agreements it defines:
analysis and alternatives discussed before non-trivial changes, decisions recorded as ADRs, and
every change reviewed by me before it's pushed.
