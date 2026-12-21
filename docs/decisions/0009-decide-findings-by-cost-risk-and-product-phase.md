---
status: Proposed
date: 2026-12-21
decision-makers: Alvaro Montero
consulted: "N/A"
---

# 0009. Decide findings by cost, risk and product phase

- **Issue**: N/A (step 0 of the "fewer owner decisions" change, decided by the owner on 2026-12-21)
- **Supersedes**: the findings rule (§1) of
  [0005](0005-adaptive-milestones-findings-rule-and-two-level-design-records.md), still `Proposed`.
  0005 decided that every finding learned during a milestone gets a destination inside that
  milestone (R1 spec decision, R2 edit a pending brief, R3 defect ticket, R4 debt ticket) or an
  owner-confirmed discard (R5), with a growth cap at 50 % of the milestone's planned tickets. The
  rest of 0005 (checkpoint, growth cap, two-level design records) stands.

**Decision**: the agent decides every finding except a spec or architecture change by weighing the
cost of applying it against the impact and probability of the risk it leaves, and by the product's
phase. High-impact risks always become tickets; trivial, clearly better changes are applied in the
PR's fix round; low-impact, unlikely risks are accepted and listed; other debt waits for the
polish phase. Owners no longer confirm discards. Target: findings tickets per planned ticket from
1.4 to ≤ 0.7 at the next closed milestone of `finance-agent`.

## Context and problem statement

A **finding** is anything learned while working a milestone that the current ticket doesn't
cover: a reviewer's non-blocking item, an inconsistency the implementer saw outside its scope, a
gap in the spec. Under 0005 every finding that isn't a spec change becomes work in the same
milestone, unless the owner confirms its discard.

**Why it matters**: the owner wants to reach a product that can be tested and iterated, with known
risks in corner cases, rather than a polished product that may turn out not to be what was wanted.
The rule does the opposite. Measured in `finance-agent` with `gh issue list --state all` on
2026-12-21 (126 issues; a ticket counts as a finding when its body carries the `Found in` line the
rule requires):

- 74 tickets came from findings against 52 planned: **1.4 findings tickets per planned one**. Per
  milestone: 1.6, 1.0, 1.7; tickets outside any milestone: 2.4. "Planned" includes specs and
  decision issues, so the ratio over work tickets is somewhat higher.
- The 50 % growth cap didn't stop growth: the owner accepted it at least 4 times in the first
  recorded window (2026-10-16 → 2026-10-26, read in the owner's messages).
- Owner confirmations of discards are 6.5 % and 4.8 % of the owner's messages in the first and
  latest recorded windows (keyword classifier, all 247 messages hand-checked, 90 % filed
  correctly). In the latest window none of them is a message about discards alone, so the
  confirmations cost the owner decisions rather than messages.
- The owner already decides this way by hand: in the latest window about 5 owner decisions defer
  tidying to after a first proof of concept, discard everything proposed for discard, or ask
  whether a risk is "minimal and unlikely" (measured, read by hand; small sample).

## Decision drivers

- Reach the spec's goal first; polish is a later phase, not a side effect of every review.
- A risk that would be expensive if it happened is never accepted silently, however unlikely.
- A change that is quick and clearly better is cheaper to apply than to track.
- The owner decides scope and architecture, not each finding; what the agent decides stays visible
  and can be undone.
- No extra step or model cost: the rule runs where findings are already handled (the fix round and
  the post-merge checkpoint, on `sonnet`).

## Considered options

- A. **Do nothing**: 0005's rule as it is.
- B. **Phase only**: while the spec is in its prove phase, debt goes to a polish list and the agent
  discards without confirmation; defects still become tickets.
- C. **Cost, risk and phase**: the rule below.
- D. **Auto-apply trivial discards only**: cosmetic discards applied without asking (the first
  framing of this change).

## Decision outcome

Chosen option: "C", because it is the only one that removes low-impact corner cases from the
milestone (B keeps them as defect tickets: 33 of the 74 were defects) while keeping high-impact
risks as tickets, and it writes down the trade-off the owner already makes by hand. D saves almost
nothing (see *Context*).

### The rule

Each finding is judged on three axes:

- **Cost to apply**: *trivial* when it adds no abstraction, dependency or public contract, and it
  either has a test or changes no behaviour. Anything else is not trivial.
- **Impact if the risk happens**: *high* when it can produce wrong money figures, lose or corrupt
  data, expose a secret or credential, or break the product's main flow; each repository may add
  to this list in its workflow document. Otherwise *low*.
- **Probability**: *likely* on the normal path or with ordinary input; *unlikely* for a corner case
  (rare input, rare state, a combination the product doesn't produce today).

And the spec declares its **phase**: *prove* (reach the goal and put it to test; the default when
the spec doesn't say) or *polish* (harden what was proven).

The first row that matches wins:

| # | The finding… | Destination | Decided by |
|---|---|---|---|
| R1 | changes the spec's what or why (metric, *not doing*, a public contract) or an architecture ADR | A decision issue blocking the spec, or a new spec | Owner |
| R2 | affects an open ticket not yet implemented, or one that will be redone | Edit that ticket's brief and comment why | Agent |
| R3 | leaves a **high-impact** risk, whatever its probability | New ticket in the same milestone | Agent |
| R4 | is **trivial** and clearly better, and its PR still has a fix round | Applied in that fix round, re-reviewed with it | Agent |
| R5 | leaves a **low-impact, unlikely** risk, or isn't worth its cost | **Accepted risk**: one line in the milestone's *Known risks* issue, with impact, probability and reason | Agent; the owner can reverse it |
| R6 | is anything else: debt, tidying, a chore, a low-impact likely defect | Phase *prove*: one line in the spec's *Polish* issue. Phase *polish*: new ticket in the same milestone | Agent |

- When unsure between R1 and another row, R1. When unsure whether an impact is high, R3.
- R4 is applied only inside a fix round that runs anyway for blocking findings; it never starts a
  fix round on its own. Without one, the finding goes on to R5 or R6.
- The *Known risks* and *Polish* issues are one each per spec, created on first use, outside the
  milestone so they don't keep it open. The spec's close-out lists both for the owner: a known risk
  can be turned into a ticket, and the polish list is the input of the next spec.
- The growth cap now counts the tickets added under R3 and R6.
- **Invariant**: every finding ends in R1–R4, in the *Known risks* list or in the *Polish* list.
  Nothing is dropped without a written reason.
- Rows R3, R4 and R6 renumber 0005's rule: its R3 and R4 tickets are R3 or R6 here, by impact.

**What we give up**: milestones that close with known, listed corner-case risks, and some debt
waiting outside the milestone that found it, against 0005's driver that a milestone leaves nothing
pending. We accept it because a later phase that reworks the product would make that polish
wasted. A finding misjudged as low impact reaches testing unfixed; it is listed, so it can be
found and reversed.

**Counterexamples tried**:

- A corner case in a money calculation (an extreme profit-and-loss value that breaks reading the
  log): unlikely, but high impact, so R3, a ticket. It held.
- A "trivial" fix that changes behaviour without a test: not trivial by definition, so it goes on to
  R5 or R6 and is never applied unreviewed. It held.
- An accepted risk that happens: it is in *Known risks* with its reason, so it is reversible. What
  the rule can't prevent is a wrong impact rating; that is the measure that must not move (below).

**Sequence**, by impact, in one PR: the shared findings reference and the queue policy (where
findings are routed), then the spec format (the phase field) and the spec close-out (reading the
two lists), with their scenarios.

**Scope**: the GitHub workflow skills and every repository that uses them; first `finance-agent`,
whose open specs default to the prove phase.

**Confidence**: medium. The over-growth is measured on one repository; the effect is estimated.
Revisit if an escaped defect of high impact traces back to an accepted risk (the impact list or its
application is wrong), if the owner reverses more than one accepted risk in five, or if the
findings ratio doesn't fall below 1.0.

### Consequences

- Good: milestones stay close to their planned size, so the goal is reached and tested sooner.
- Good: fewer owner decisions; the owner reads two lists at close-out instead of confirming each
  discard.
- Good: trivial improvements land in the PR that found them instead of becoming tickets.
- Bad: corner-case defects ship knowingly. Mitigated: high-impact ones never do, and every accepted
  risk is listed with its reason.
- Bad: "trivial" and "high impact" are judgments made on `sonnet` without reading the code (the
  checkpoint) or by the orchestrator in the fix round. Mitigated: both definitions are checkable
  facts (an abstraction added, a test present, money or data touched), and doubt goes to the safer
  row (R1, R3).
- Bad: debt waits outside its milestone and may never be done, the risk 0005 rejected the cooldown
  option for. Accepted while the product is proving itself; the polish phase brings it back.

### Confirmation

- The work queue's scenarios cover: a high-impact corner case becomes a ticket; a trivial
  non-blocking finding rides on an existing fix round, and without one goes to the lists; a
  low-impact unlikely risk goes to *Known risks* without asking the owner; debt goes to *Polish* in
  the prove phase and becomes a ticket in the polish phase.
- The spec shaping scenarios cover: a new spec states its phase; the close-out lists the *Known
  risks* and *Polish* issues for the owner.

**Success measure**:

- Findings tickets per planned ticket at the next closed milestone of `finance-agent`: target
  ≤ 0.7 (estimated: debt and low-impact corner cases leave the milestone; the share isn't known until
  the 74 existing findings are re-rated), baseline 1.4 (measured above), read with the same
  `gh issue list` count.
- Owner messages per merged PR over the first ≥ 10 merged PRs after the change: target ≤ 3.0
  (estimated: no discard confirmations or growth acceptances), baseline 3.19 (measured, latest
  window), read with the session-metrics owner-message classifier.
- Escaped high-impact defects that trace back to an accepted risk: target 0; accepted risks the
  owner reverses: counted, revisit above one in five.

## More information

- The owner's reasoning (2026-12-21): apply a change when it is quick and clearly better; when it
  adds complexity, weigh it; accept a risk whose probability and cost are both low; take a costly
  risk into account even when unlikely; polish belongs to a later phase, after the product has been
  tested.
- Doubt review: not run. The decision changes skill prose and is cheap to reverse; run it before
  accepting if the first milestone under this rule raises doubts.
