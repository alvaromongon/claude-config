# Efficiency

How much the configuration costs per merged pull request, and how each change to it moves that
number. Decision: [ADR 0007](decisions/0007-readme-as-landing-page-with-a-measured-efficiency-log.md).

## History

One row per window; a window measures one configuration change. Data:
[`efficiency.csv`](efficiency.csv).

<!-- efficiency:history:start -->
| Change | Repo | Window | Merged PRs | $/PR (est.) | Owner msgs/PR | Owner PRs/merged PR | Clean 1st review | Review rounds | Active min/PR | Tokens/PR | Limit hits | Fixed context main / subagent | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline | alvaromongon/finance-agent | 2026-10-16 → 2026-10-26 | 36 | 7.58 | 3.36 | 0.08 | 38% | 1.86 | 30 | 18,480,735 | 5 | 72660 / 54713 |  |
| [Orchestrator on Sonnet](https://github.com/alvaromongon/claude-config/issues/11) | alvaromongon/finance-agent | 2026-11-02 → 2026-11-21 | 12 | 12.53 | 3.42 | 0.50 | 10% | 2.30 | 27 | 26,970,232 | 0 | 77358 / 59667 | Harder ticket mix: 10% of PRs clean at first review (baseline 38%) and 2.30 review rounds (1.86), so reviews and fixes on Opus and Sonnet carry $74.75 of the $150.38. The change held: the orchestrator ran on Sonnet, $0.71 per merged PR. Its effect on cost can't be isolated here: in the baseline, orchestration and the owner's interactive work shared the main session ($3.20 per PR); here the two together cost $3.09 per PR. |
| [Scoped re-review](https://github.com/alvaromongon/claude-config/issues/13) | alvaromongon/finance-agent | 2026-11-23 → 2026-12-13 | 26 | 7.70 | 2.92 | 0.15 | 58% | 1.17 | 26 | 18,637,467 | 0 | 75188 / 61579 | Easier ticket mix: 58% of PRs clean at first review (baseline 38%, previous window 10%) and 1.17 review rounds (1.86), so fewer fixes and re-reviews to scope. Cost per PR returned to the baseline level, but this window doesn't isolate what the scoped re-review saved per re-review. Escaped defects traced on 2026-12-19: none attributable to the change (#13). |

Models by role and Claude Code versions in each window (⚠: a model changed inside it):

| Change | Main | Orchestrator | Writers | Reviewers | Claude Code |
|---|---|---|---|---|---|
| Baseline | opus-5-5; sonnet-5-5 | — | sonnet-5-5 | opus-5-5 | 2.1.299 → 2.1.308 (3) |
| [Orchestrator on Sonnet](https://github.com/alvaromongon/claude-config/issues/11) | opus-5-5; sonnet-5-5 | sonnet-5-5 | sonnet-5-5 | opus-5-5 | 2.1.309 → 2.1.326 (5) |
| [Scoped re-review](https://github.com/alvaromongon/claude-config/issues/13) | sonnet-5-5; opus-5-5 | sonnet-5-5 | sonnet-5-5; opus-5-5 | opus-5-5 | 2.1.330 → 2.1.345 (2) |
<!-- efficiency:history:end -->

## Method

- **Source**: Claude Code's local session transcripts of real work in a **public** repo, read by
  the [`session-metrics`](../skills/session-metrics/SKILL.md) skill. Transcripts stay private;
  only the aggregated row is published.
- **Window**: starts on the day a change lands here and closes after at least 10 merged PRs. One
  change per window, so each step in the chart has one cause.
- **Two tracks**: a change gets a window when it is expected to move a metric by ≥ 10% or changes
  what reaches the owner. A change too small for a window to resolve (< ~10%) or deterministic
  (a script, a check) is measured in the workflow sandbox instead and applied without a window,
  in parallel with the open one; its issue records the lab result, and it gets no row here. Each
  round's issue lists its changes by track and order.
- **Measured**: tokens, merged PRs (from GitHub, owner merges included, bot PRs left out), review rounds (code-review
  runs per PR not started by another reviewer), PRs clean at the first review (one round, no fix),
  owner messages, active agent minutes (gaps between events of up to 15 minutes; longer ones count
  as paused), usage-limit hits, and the fixed context of each transcript's first call. Only events
  dated inside the window count, so a session that spans its edge adds only its work inside it.
- **Models and Claude Code** (measured): a window measures a configuration change, but models and
  Claude Code change too, so each row records both, from the transcript events inside the window:
  the models each role group used (`main`; `orchestrator`; writers: implement, fix, checkpoint;
  reviewers: code and security review) and the lowest and highest Claude Code version, with how
  many ran. Subagents of no known role are left out. A group that used two models of one family
  (Opus 5.5, then 5.6) is a **model change inside the window**: the cell dates the first use of the
  second one and the pages flag it with ⚠; say in the window's `--note` what it may have moved.
  Two families side by side are not a change. Versions are not flagged: Claude Code updated inside
  every window recorded so far.
  The three windows recorded before this were filled on 2026-12-29 from the transcripts kept then;
  their other figures were not recalculated.
- **Restated baseline** (2026-11-21): first recorded as 31 merged PRs and $8.83 per PR, counting
  only the merges agents ran; GitHub shows 36 merged in that window, not counting 4 Dependabot PRs,
  so it is now $7.58 per PR, and owner messages and active minutes per PR fall in proportion.
  Totals are unchanged.
- **Estimated**: cost, at list prices per model with cache writes at 1.25×/2× of the input price
  and cache reads at that model's rate (0.05× on Opus and Sonnet 5.5, 0.025× on Fable 5.1). A subscription is billed by plan; the prices only make windows comparable.
- **PRs that reached the owner per merged PR** (read with `gh api`, only with `--repo`): merged PRs in
  the window that the work queue **escalated** (`ready-for-human` added, on the PR or on the issue it
  closes, while the PR was open), plus PRs **opened in the window and still open at its end** (left for
  review); each PR counts once, bot PRs are left out. A PR left open in one window and merged in the
  next is counted in both (open at the first end, escalated or not in the second). **Owner merges are
  not measured**: the queue merges with `gh pr merge` through the owner's own login, so `merged_by` is
  the owner for every PR (78 of 78 PRs merged in the three windows, Dependabot included) and a merge
  leaves no other trace. The nearest proxy, a queue "Checkpoint" comment right after the merge, is
  absent from 21 of the 62 non-escalated PRs (early queue runs and the owner's own PRs look alike), so
  the figure is a lower bound.
- **Not in the transcripts**: defects that escape review (bugs filed later, reverts) — checked
  with `gh` over the same window before keeping a change.
- **Keep a change** when cost per merged PR falls and owner messages per PR, review rounds and
  escaped defects don't rise. Field windows are noisy (ticket mix changes): an effect under ~10% is
  not conclusive. Every window is published as it came out, with a note when something other than
  the change moved the figures; none is held back waiting for a cleaner one.

### Recording a window

```bash
python3 skills/session-metrics/scripts/session_metrics.py ~/.claude/projects/<project> \
  --since YYYY-MM-DD --until YYYY-MM-DD \
  --record docs/efficiency.csv --repo <owner>/<name> --change "<change>" --issue <n> \
  [--note "<what else moved the figures>"]
python3 skills/session-metrics/scripts/efficiency.py   # re-render README and this page
```

The Docs check fails when the README or this page no longer matches the CSV.
