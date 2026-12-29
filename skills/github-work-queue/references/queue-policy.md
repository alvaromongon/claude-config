# Queue policy

## Preconditions

The repo is set up by `github-workflow-setup`: `docs/agents/workflow.md` exists and the push
policy lets agents push `issue-*` branches. If not, stop before the first ticket and say what's
missing — without push rights every ticket would end as a local branch.

Claude Code is 2.1.339 or later: the review of step 2 passes flags that older versions don't have.
Check it with `"$CLAUDE_CODE_EXECPATH" --version`, the binary running this session (`claude` on the
path can be another one: the desktop app brings its own). If it is older, or no version comes back,
stop before the first ticket and say so.

Read the repo's `Work mode` there. `standard` or no value: follow this policy as written.
`prototype`: read `../../github-workflow-setup/references/modes.md` first; what it changes replaces the
matching steps below, and the rest of this policy applies as is. Say the mode in the report.

In a cloud session, read `../../github-workflow-setup/references/cloud.md` before anything else, and
tell every subagent you spawn to do the same.

## Building the queue

List open issues labeled `ready-for-agent` (optionally scoped to one milestone if the user asked
for that). Compute the **frontier** per `../../github-workflow-setup/references/dependencies.md`:
issues in that set whose blocking issues are all closed. Only the frontier is workable right now;
the rest wait for their blockers. Leave out issues that already have a linked PR
(`gh issue view <n> --json closedByPullRequestsReferences`): they are waiting for review from an
earlier run (`Unattended merge: no`), and implementing them again would open a duplicate PR.

Outlines (`../../github-refine/references/tracer-bullets.md` › *Outline issues*: no `ready-*`
label, body headed `## Outline`) are never implemented. If an outline in the milestone of a queued
issue (or the milestone the user scoped the run to) has all its blockers closed, run a *Checkpoint* before the first ticket, so it is briefed and can join
the frontier.

## Waiting PRs

With `Unattended merge: no`, PRs wait for review side by side, each branched from the same
default branch; once the human merges one, the others can conflict with it. (With `yes` this
can't happen: each ticket is merged before the next one branches.) So before the per-ticket loop,
check every open PR linked to a `ready-for-agent` issue (`gh pr view <n> --json mergeable`) and,
for each `CONFLICTING` one, spawn an implementer subagent to refresh it: `gh pr checkout <n>`,
`git pull --no-rebase origin <default branch>`, resolve keeping both sides' intent, run the local
gate, `git push origin <issue branch>` (a normal push — never rewrite the branch). Then review it
again (step 2 below) and wait for CI, and leave it ready for review. If a conflict can't be
resolved without guessing at intent, escalate that ticket. Re-run the queue after merging a
waiting PR to refresh the rest.

## Orchestrator

You run this policy as a subagent on `sonnet`, started by the skill in the main session
([ADR 0008](../../../docs/decisions/0008-run-the-work-queue-orchestrator-as-a-foreground-sonnet-subagent.md)).
The session model doesn't matter: yours is fixed for the whole run.

Pass `run_in_background: false` on every `Agent` call and wait for it, so your turn never ends
while a subagent runs: a background subagent ends your turn, you return, and the main session takes
over the queue on its own model. Put the two reviewers in one message, so they still run in
parallel. You can't ask the owner anything: what needs them goes in the end-of-run report.
Your report, PR comments and every subagent prompt stay Markdown — never `html-presenter`.

## Subagent models

Pass `model` on every `Agent` call
([ADR 0003](../../../docs/decisions/0003-assign-models-per-skill-by-role.md)): `"sonnet"` for
implementer subagents (implement, fix loop, refreshing a conflicting PR) and `"opus"` for both
reviewers. The reviewers are the only gate before an unattended merge, so they run on a stronger
model than the one whose work they check. The checkpoint subagent runs on `"sonnet"`: it follows
rules over findings already produced and never reviews code
([ADR 0005](../../../docs/decisions/0005-adaptive-milestones-findings-rule-and-two-level-design-records.md)).
Aliases only, never model IDs.

## Per-ticket loop

For each issue on the frontier, one at a time (no parallel worktrees in this version — see ADR
0001's deferred work):

1. **Implement**: spawn a subagent (via the `Agent` tool, `model: "sonnet"`, fresh context) with
   a prompt that invokes `github-implement` with the issue number as argument. Wait for it to
   finish; collect branch/PR.
2. **Review** (`prototype`: only for a guarded PR, `modes.md` › *Guarded PRs*; otherwise go to
   step 4): record the PR's head SHA (`gh pr view <n> --json headRefOid -q .headRefOid`) —
   the fix loop re-reviews from it. Spawn two **separate** subagents in parallel
   (`model: "opus"`, fresh context each, never the implementer's), each with `isolation: "worktree"` and told to run
   `git fetch origin pull/<n>/head && git checkout --detach FETCH_HEAD` in that worktree first —
   so both review exactly the PR's head, without touching each other's or the main session's
   working tree. Not `gh pr checkout <n>`: the implementer usually leaves the issue branch checked
   out in the main checkout, and git refuses to check out one branch in two worktrees:
   - one invoking `code-review` for correctness, with exactly these arguments:
     `medium --include-nits --include-pre-existing <PR number>`. Without the flags the skill can
     leave out nits and bugs that predate the change, which the checkpoint has to route; without
     a level it reuses the last one the owner typed;
   - one invoking `security-review`, which reviews the pending changes of the checked-out branch
     against the default branch, i.e. the PR's diff.

   Tell both reviewers to tag each non-blocking finding with `impact: high (<category>) | low`,
   `probability: likely | unlikely` and `trivial: yes | no`, per `findings.md` › *The rule*: they
   saw the code, the checkpoint won't.

   Tell the `code-review` reviewer to also report, as findings, a change to a main flow that
   doesn't update `docs/flows.md`, and a change that contradicts an accepted ADR, a `Proposed` ADR
   of the open milestone or the spec's *Decisions*.

   Both report-only, neither edits code nor pushes. This is the only review gate before an
   unattended merge, so security findings get the same weight as correctness findings here, not
   left to CI's CodeQL pass alone. Tell each reviewer it **must** invoke its skill through the
   Skill tool — not "if available": given the option, reviewers skip `code-review` and review by
   hand. Also tell the security reviewer it must run every sub-task `security-review` asks for, each
   through `Agent` with `run_in_background: false`, however small the diff: otherwise it skips them. Afterwards remove both worktrees (`git worktree remove --force <path>`, then
   `git branch -D worktree-agent-*`): they hold another commit, so Claude Code keeps them.
3. **Fix loop**: if either review raises blocking findings, spawn one more implementer subagent to
   address them, referencing both reviews' findings verbatim. Add the non-blocking findings that
   the reviewer tagged `trivial: yes` (`findings.md` › R4), marked as optional: the implementer applies each
   one in its own commit, or leaves it if it isn't trivial once in the code. Never start a fix
   round for R4 findings alone. One retry only — if it's still not
   clean after that, escalate (see below), don't keep looping.

   Then re-review **only the fixed findings and the fix diff**, not the whole PR again: the first
   reviews already covered it, and a second full review costs as much as the first. Run
   `git fetch origin pull/<n>/head` and check the range `<reviewed SHA>..FETCH_HEAD`. If it holds
   a merge commit (`git rev-list --merges`) or the reviewed SHA is no longer an ancestor of the
   new head (`git merge-base --is-ancestor`), the range isn't the fix alone: run step 2 again in
   full instead. Otherwise spawn, in one message and set up like step 2's reviewers (`opus`,
   worktree on the new head, report-only):
   - a **code re-reviewer**, always, with every blocking finding verbatim. It says for each one
     whether it is fixed, and reports new problems in `git diff <reviewed SHA>..HEAD` only (which
     includes any R4 commits). Tell
     it not to invoke `code-review`: that reviews the whole PR again.
   - a **security re-reviewer**, only if a blocking finding is about security — whichever review
     raised it: the code review may block what the security review rated non-blocking — or the
     fix touches security-relevant surface: `git diff --name-only` of the range lists a path under
     `.github/`, a dependency manifest or lockfile, a container or deployment file, a file whose
     path names secrets, credentials, tokens or auth, or an area of the brief's *Sensitive
     areas*. Same scope: the security-relevant blockers and the fix diff, without invoking
     `security-review`. Otherwise the first security review stands; say so in the report.

   A blocking finding not fixed, or a new blocking one, means the fix loop didn't produce a clean
   review.
4. **CI**: wait for the PR's checks (`gh pr checks <n> --watch` or poll) to go green. In
   `prototype`, where CI is the only gate, a PR with no checks at all isn't green: escalate it.
5. **Merge or hand off**: if any commit of the PR carries a `Lowered-bar:` trailer
   (`git log --format=%B <base>..<head> | grep '^Lowered-bar:'`), don't merge, whatever the
   setting below: escalate the ticket (*Escalation*) quoting the trailer, since only the owner
   may accept a lowered bar. Otherwise, if everything above is clean and `docs/agents/workflow.md` says
   `Unattended merge: yes` (the default), merge (`gh pr merge --squash` or the repo's configured
   strategy). With `Unattended merge: no`, stop at "ready for your review" instead — but keep the
   ticket marked done on this skill's side and continue the queue; don't block other frontier
   tickets on this one's human review.
6. **Checkpoint** (`prototype`: none; file the findings per `modes.md` › *Findings*): collect the ticket's findings — the PR's *Learned* section and every
   non-blocking finding of the first reviews and the re-reviews that the fix round didn't
   address (R4 candidates left unapplied included), each with its tags and the PR it came from — and run a *Checkpoint* if there are any, or if an
   outline in the milestone now has all its blockers closed. Also after an escalated ticket: its non-blocking findings count too.
   Otherwise skip it and say so in the report.
7. **Recompute the frontier** (closing this ticket may unblock others, and the checkpoint may have
   briefed outlines or added tickets) and continue.

## Escalation

Same triggers as `github-implement`'s stop conditions, plus:
- the fix loop in step 3 didn't produce a clean review;
- a commit of the PR carries a `Lowered-bar:` trailer (step 5).

When a brief's acceptance criteria already require a sensitive area its *Sensitive areas* field
doesn't list, escalate it while building the queue instead of spawning an implementer that would
only stop.

On escalation: leave the ticket's branch/PR as-is, label it back to `ready-for-human` with a
comment explaining why, and **keep processing the rest of the frontier** — one stuck ticket
doesn't stall tickets that don't depend on it.

## Checkpoint

Spawn one subagent (`Agent`, `model: "sonnet"`, fresh context). Its prompt carries the findings
verbatim with their source PR, the milestone and its spec issue. It may read the spec (including
*Decisions*) and the milestone's issues with `gh`; it **never** reads a diff, checks out a branch
or explores the codebase — that is the reviewers' job and the expensive part. A question only the
code can answer is routed as R1 or written into a brief as unverified. Its tasks:

1. **Route** each finding per `../../github-workflow-setup/references/findings.md` (merge
   duplicates first; check the growth cap; read the spec's `## Phase`, `prove` when missing).
   Apply R2, R3, R5 and R6 directly — the agent decides inside the spec's bounds; R4 no longer
   applies after the merge, so a trivial finding goes on to R5 or R6. Don't apply R1: return it
   for the owner. When unsure, R1; when unsure whether an impact is high, R3.
2. **Brief** each outline whose blockers are all closed: replace its body with a brief
   (`../../github-triage/references/brief-format.md`) built from the outline, the spec and what
   the earlier tickets learned, and label it the way `github-refine` does. It can't pre-approve a
   sensitive area: go through the criteria one by one as the brief format says, and if the slice
   needs one, label it `ready-for-human` and propose the area. The same goes for a criterion that
   R2 adds to a brief already written.
3. **Spot pivots**: if an outline no longer fits — what was learned changes its outcome, its
   blockers or the order of the slices — don't brief or rewrite it; return it as a pivot with the
   reason, for `/github-refine` to re-refine (`opus`, owner-approved). If the spec's metric,
   *not doing* or appetite would move, return it as R1 instead.
4. **Record decisions**: a design choice settled while briefing goes into the spec's *Decisions*
   as "settled in checkpoint (date, PR #n)". The checkpoint is the only writer of *Decisions*
   while the milestone is open, and runs between tickets, never during a review.
5. **Leave a record**: one comment on the ticket's PR — findings routed (rule → destination),
   outlines briefed, pivots, R1 items returned, lines added to *Known risks* and *Polish*, and the
   growth-cap count. The spec's close-out
   reads these comments instead of reviewing the milestone's code again.

## Routing at the end of the run

Run one last checkpoint for the findings you noticed yourself while orchestrating (a plan step
with no issue, a check that didn't run). Then put every returned R1 and pivot item in the report
for the owner: R1 with its `/github-shape` call, pivots with their `/github-refine` call. List the
lines this run added to *Known risks* and *Polish* with their issue links, as information the owner
can reverse, not as questions. Nothing is left as a loose list.

## End-of-run report

Summarize, naming the work mode: merged, waiting-for-human-review (including refreshed ones), escalated (with reason),
still-blocked (with what they're waiting on), what the checkpoints routed and briefed (with the
growth-cap count), the R1 and pivot items waiting for the owner, and the lines added to *Known
risks* and *Polish*. In `prototype`: which PRs were merged without a review, which were guarded, and
the findings added to the `Prototype findings` issue, high-impact ones first.
