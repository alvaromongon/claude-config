# Decision log

Architecture Decision Records (MADR 4.0) for this repository. One file per decision; the issue
tracks the work, the ADR holds the reasoning.

ADRs 0001–0003 predate the *Success measure* rule (`quality-baseline` › *Decision ↔ check
traceability*) and are not retrofitted; the rule applies from 0004 on.

| # | Title | Status |
|---|---|---|
| [0001](0001-github-driven-triage-refinement-and-autonomous-implementation.md) | GitHub-driven workflow for triage, refinement, and autonomous ticket implementation | Accepted |
| [0002](0002-per-repository-push-and-merge-policy.md) | Per-repository push and merge policy instead of a global "never push" rule | Accepted |
| [0003](0003-assign-models-per-skill-by-role.md) | Assign a model per skill by role, using family aliases | Accepted |
| [0004](0004-three-layer-baseline-decisions-shaping-implementation.md) | A three-layer baseline: decisions, shaping and implementation, with a new `github-shape` | Accepted |
| [0005](0005-adaptive-milestones-findings-rule-and-two-level-design-records.md) | Adaptive milestones: a findings rule, a post-merge checkpoint and two-level design records | Proposed |
| [0006](0006-self-contained-adrs-and-glossary.md) | ADRs and the glossary are self-contained; references point towards them | Proposed |
| [0007](0007-readme-as-landing-page-with-a-measured-efficiency-log.md) | The README is a landing page with a measured efficiency log; topic documents own their topics | Accepted |
| [0008](0008-run-the-work-queue-orchestrator-as-a-foreground-sonnet-subagent.md) | Run the work-queue orchestrator as a foreground Sonnet subagent | Accepted |
| [0009](0009-decide-findings-by-cost-risk-and-product-phase.md) | Decide findings by cost, risk and product phase | Proposed |
| [0010](0010-set-a-work-mode-per-repository.md) | Set a work mode per repository: full checks, or a prototype mode without reviews | Proposed |
