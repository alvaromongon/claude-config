# Findings

Where something learned during a milestone goes, so nothing is lost and each milestone stays
self-contained, and the goal comes before polish. Design:
[ADR 0005](../../../docs/decisions/0005-adaptive-milestones-findings-rule-and-two-level-design-records.md)
(milestones, checkpoint, growth cap) and
[ADR 0009](../../../docs/decisions/0009-decide-findings-by-cost-risk-and-product-phase.md) (this rule).

A **finding** is anything learned while working a milestone that the current ticket doesn't
cover: a reviewer's non-blocking item, an inconsistency the implementer saw outside its scope
(its PR's *Learned* section), a gap in the spec, a step of the plan with no issue.

## The rule

Judge each finding on three axes, and read the spec's **phase** (`## Phase` in the spec: `prove`
to reach the goal and put it to test, the default when missing; `polish` to harden what was proven):

- **Cost to apply**: *trivial* when it adds no abstraction, dependency or public contract, and it
  either changes no behaviour or changes it, with a test, only in code that can't produce a
  high-impact effect (below). Anything else is not trivial.
- **Impact if the risk happens**: *high* when it can produce wrong money figures, lose or corrupt
  data, expose a secret or credential, or break the product's main flow, plus whatever the repo's
  `docs/agents/workflow.md` adds under *High impact*. Otherwise *low*.
- **Probability**: *likely* on the normal path or with ordinary input; *unlikely* for a corner case
  (rare input, rare state, a combination the product doesn't produce today).

**Who rates them**: whoever saw the code — the reviewer for a review finding, the implementer for a
*Learned* line — tags each finding `impact: high (<category>) | low`, `probability: likely |
unlikely`, `trivial: yes | no`. The router applies the table to the tags and never re-rates from
the text. A finding with a missing tag, or one that mentions money, data, secrets or the main flow
without `impact: low`, is R3.

The first rule that matches wins:

| # | The finding… | Destination | Decided by |
|---|---|---|---|
| R1 | changes the spec's what or why (metric, *not doing*, a public contract) or an architecture ADR | A `decision` issue blocking the spec, or a new spec — both through `github-shape` | Owner |
| R2 | affects an open ticket not yet implemented, or one that will be redone, and isn't high impact | Edit that ticket's brief (new acceptance criterion) and comment why | Agent |
| R3 | leaves a **high-impact** risk, whatever its probability | New ticket in the same milestone | Agent |
| R4 | is **trivial** and clearly better, and its PR still has a fix round | Applied in that fix round | Agent |
| R5 | leaves a **low-impact, unlikely** risk, or isn't worth its cost | Accepted risk: a line in the spec's *Known risks* issue | Agent; the owner can reverse it |
| R6 | is anything else: debt, tidying, a chore, a low-impact likely defect | Phase `prove`: a line in the spec's *Polish* issue. Phase `polish`: new ticket in the same milestone | Agent |

When unsure between R1 and another rule, pick R1: a wrong call then costs the owner a question,
not a design change made unseen. When unsure whether an impact is high, pick R3.

## Applying it

- **R2**: add the criterion to the brief under *Acceptance criteria*, and a comment on the issue
  quoting the finding and where it came from.
- **R3 / R6 tickets**: a new issue whose body is a brief (`../../github-triage/references/brief-format.md`)
  plus a first line `**Found in**: #<PR or issue> (R3|R6)`, in the milestone of the ticket that
  produced the finding (none if that ticket has none, linking it instead). Label it the way
  `github-refine` does: `ready-for-human` when it needs human judgment, manual testing or a
  sensitive area you wouldn't pre-approve, `ready-for-agent` otherwise. When a pending ticket
  needs the fix first, add the blocking edge (`dependencies.md`).
- **R4**: only inside a fix round that runs anyway for blocking findings (the work queue passes it
  to the fix implementer with them, and the scoped re-review checks it); it never starts a fix
  round on its own. Without one, route the finding on to R5 or R6. If the implementer finds it
  isn't trivial once in the code, it leaves it and it goes on to R5 or R6 too.
- **R5 / R6 lists**: one issue each per spec, created on first use, with **no milestone** (so they
  don't keep the milestone open), titled `Known risks: <spec title>` and `Polish: <spec title>`,
  linked from the spec in a comment. Add one checklist line per finding:
  `- [ ] <finding> — impact <low>, probability <unlikely|likely>, <reason> — found in #<PR>` (the
  polish list drops impact and probability when they don't apply). Also comment the routing on the
  PR or issue the finding came from, so the decision not to act now is recorded where it was found.
- **Who applies it**: the work queue applies R4 in the fix round, and its checkpoint applies R2,
  R3, R5 and R6 on its own and returns R1 to the owner
  (`../../github-work-queue/references/queue-policy.md` › *Checkpoint*). The end-of-run report
  lists what went to *Known risks* and *Polish*, so the owner can reverse any of it. Outside the
  queue, whoever finds it proposes the routing and applies it after the owner approves.
- **Close-out**: `github-shape` shows both issues to the owner when it closes the spec. The owner
  keeps or reverses each known risk (or a random sample of 10 when there are more), and the
  outcome is commented on the issue, so the reversal rate can be counted. The polish list ends in an
  explicit choice: a polish spec, or closed as not worth doing.
- **Retro input**: a finding that shows a gap in the process (something the quality baseline, a
  review or refinement should have caught) is also tagged `retro` in the routing table.
- **Never** edit closed issues, reopen merged PRs or rewrite the milestone; the milestone only
  gains tickets.

## Growth cap

Count the open and closed issues in the milestone whose `**Found in**` line says R6 (R3 tickets
are never capped: a high-impact risk is not the owner's to trade for scope). When routing one more
R6 ticket would take that count above **50 %** of the milestone's other issues (the ones
`github-refine` created), route it as R1 instead: the owner decides whether to accept the growth
and update the spec's appetite, move the rest into a new spec, or cut. The threshold is an
estimate under review (ADR 0005).

## Invariant

Every finding ends in R1–R4 or as a line in the *Known risks* or *Polish* issue; nothing is dropped
without a written reason. A milestone is done only when none of its issues is open (the two lists
have no milestone).
