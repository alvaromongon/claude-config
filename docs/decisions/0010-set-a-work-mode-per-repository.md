---
status: Proposed
date: 2026-12-23
decision-makers: Alvaro Montero
consulted: "N/A"
---

# 0010. Set a work mode per repository: full checks, or a prototype mode without reviews

- **Builds on**:
  [0001](0001-github-driven-triage-refinement-and-autonomous-implementation.md), which created the
  work queue: each ticket is implemented by one subagent, reviewed by two others (correctness and
  security) and merged when both reviews and CI are green.
  [0002](0002-per-repository-push-and-merge-policy.md), which lets each repository state its own
  push and merge policy, with the safe option as the default.
  [0009](0009-decide-findings-by-cost-risk-and-product-phase.md) (proposed), which decides where a
  finding goes by its cost, its risk and the product's phase.

**Decision**: each repository states a work mode. `standard`, the default, keeps today's checks.
`prototype` drops the two reviews, the checkpoint and most of the refinement, and relies on tests,
CI and an easy revert. We expect about 45 % less cost per merged pull request in a prototype
repository (estimated below).

## Context and problem statement

The work queue spends the same on every repository. It was tuned on `finance-agent`, where a wrong
figure costs money. A game prototype with no users, no data and a static site has almost nothing to
lose: a bad merge is undone with one revert. There, most of the checking buys safety nobody needs.

**Why it matters**: the checks are about half of the cost. In `finance-agent`, a merged pull request
costs an estimated $7.70 (list prices, latest window, 26 pull requests), and what `prototype`
removes was:

- **47 %** of the estimated cost in the baseline window (2026-10-16 → 2026-10-26): code review 29 %,
  security review 10 %, fix rounds 5 %, checkpoint 3 %;
- **50 %** in the next window (2026-11-02 → 2026-11-21, a harder mix of tickets): reviews and fixes
  $74.75 of $150.38.

Both come from session transcripts; tokens are measured, cost is estimated at list prices. One
repository, one owner. The latest window has no breakdown: with fewer review rounds, its share is
probably lower.

ADR 0009's `prove` phase doesn't cover this: it decides what to do with a finding once a review has
been paid for.

## Decision drivers

- Spend in proportion to what a mistake costs in that repository.
- A repository that never chose stays exactly as it is.
- One switch and one place that explains it; no second set of skills.
- What stays expensive even in a prototype (a leaked credential, a compromised workflow or
  dependency) keeps its review.
- The way back to full checks is planned, not improvised.

## Considered options

- A. **Do nothing**: every repository pays for the full checks.
- B. **A mode per repository**, with named modes that change several steps together.
- C. **A switch per step**: each repository turns the code review, the security review and the
  checkpoint on or off.
- D. **Cheaper reviewers everywhere**: reviews on a smaller model, or only one of them.
- E. **A mode per ticket**, as a label.
- F. **No queue in prototypes**: work interactively, without issues.

## Decision outcome

Chosen option: "B", because it puts the decision where the cost of a mistake is known (the
repository, as ADR 0002 did with the push policy) and keeps it to one word that is easy to audit.
C allows the same and more, but its combinations would each need checking, and some make no sense
(a checkpoint with nothing to route). D lowers the bar where it matters and saves less where it
doesn't. E asks for a decision on every ticket, which is the load the workflow tries to remove. F
is cheap, but loses the backlog and the unattended runs, the reason to use the queue.

In `prototype`:

- **No review, except for guarded pull requests**: those that touch workflows, agent settings,
  dependencies, deployment files, secrets or an area the ticket marks as sensitive get the full
  reviews.
- **Green CI is the gate**, with tests written first for rules and data; what is judged by eye is
  checked in the running application and leaves a screenshot.
- **Fewer, larger tickets**, all briefed at once.
- **One list of findings per repository**, written by the orchestrator, with no checkpoint. A
  finding that changes the goal or has high impact still reaches the owner.
- **The rest stays**: push policy, no merge with a lowered bar, stop conditions, escalation.

Only the owner sets the mode. A repository qualifies when nobody depends on it, it holds no
personal data, money or production credentials, a revert undoes any merge, and CI runs tests and
build on pull requests.

**What we give up**: defects that a review would have caught reach the default branch, and unreviewed
code piles up. We accept it because in those repositories a revert undoes the damage and much of the
code will be thrown away. Going back to `standard` starts with one review of the code that is kept.

**Counterexamples tried**:

- A prototype ticket adds a dependency that runs code at install time: its manifest makes the pull
  request guarded, so it is reviewed. It held.
- A prototype gets real users and nobody changes the mode: no rule detects it. The setup skill's
  audit asks for the conditions again, but only when someone runs it. It holds only in part.
- A defect in a shared rule spreads through the next ten tickets: the tests are the only net. It
  holds only if rules and data are tested, which is why that part of TDD stays.

**Sequence**: the mode and its reference first, with the queue, implementation, refinement and setup
skills reading it; then its first repository, `Terrain`, a browser game; then the measurement.

**Scope**: the GitHub workflow skills. No effect on repositories without the setting, `finance-agent`
included.

**Confidence**: medium on the saving (the shares are measured on one repository with other work);
low on quality (no data yet). Revisit if the saving is under 25 %, if more than one merged pull
request in ten is reverted, or if a guarded area is changed without a review.

### Consequences

- Good: a prototype costs about half per pull request, and each ticket waits for less.
- Good: nothing changes where the mode isn't set.
- Good: the owner sees results sooner, which in a prototype is the real check.
- Bad: more defects reach the default branch and, where merging publishes, the public.
- Bad: two behaviours to maintain and to keep in the scenarios. Mitigated: one document holds every
  difference.
- Bad: with every ticket briefed at once, a later ticket can't use what an earlier one taught.
  Mitigated: there are few, and an ambiguous one stops and is escalated.
- Bad: the mode can outlive its conditions. Mitigated in part by the audit.
- Bad: larger tickets make cost per pull request a weaker measure (see below).

### Confirmation

The skills' scenarios cover: a prototype ticket merged on green CI without reviewers; a guarded pull
request that gets both reviews; a repository without the setting behaving as before; the setup skill
asking the owner and refusing the mode when a condition fails.

**Success measure**:

- **Saving**: the same three tickets run in the sandbox repository in both modes; the estimated cost
  per ticket in `prototype` is at least 25 % lower (expected about 45 %). Same tickets, so their size
  doesn't distort it. Measure before the mode is used in a second repository.
- **Quality**: in the first ten merged pull requests of `Terrain`, at most one reverted, and none in
  a guarded area merged without a review.

Cost per merged pull request in `Terrain` is recorded but not compared with `finance-agent`: tickets
and domain differ.

## More information

- The shares come from this configuration's own efficiency log and the plan of its first efficiency
  round, both read on 2026-12-23.
- The owner's reasoning (2026-12-23): in a repository where being wrong costs nothing for now, it is
  better to focus on the goal than to spend tokens on avoiding errors.
- Doubt review by a fresh-context subagent: not run. The change is skill text, off by default and
  undone by removing one line.
