# Delivery conventions

## Branch

One branch per issue, created from the repo's default branch:
`issue-<number>-<short-slug-from-title>`. Verify the working tree is clean and the default branch
is up to date before branching (`git status`, `git pull`) — never force-reset over local state you
didn't create this session.

## Commits

Small, logical, each referencing the issue (`#<number>` in the body). TDD red/green/refactor steps
can be separate commits or squashed at the end — whichever makes the diff easiest to review; don't
leave a broken intermediate commit as the final history.

## Push policy

Push and open the PR only if the repo's push policy allows it (`CLAUDE.md` › *Push and merge
policy*, see `github-workflow-setup`'s `references/autonomy.md`). If the repo has no policy or it
doesn't cover `issue-*` branches, stop after the local commits and report the branch — the human
pushes.

## Pull request

Open with `gh pr create`, body covering:
- **Summary**: open with one sentence on the outcome and its impact (what the user or the system
  gains, with a figure when there is one), then what changed and why, tied to the issue's
  acceptance criteria. Trade-offs accepted along the way go here too.
- **Evidence**: test output showing the change (failing → passing), or before/after for anything
  visual.
- **Flows**: when the change alters a main flow, the PR updates `docs/flows.md` (`quality-baseline`
  › *Flow document*) and says which flow; otherwise "No flow changed".
- **Learned**: findings outside this ticket's scope — an inconsistency, a defect in earlier work,
  debt, a gap in the spec or in a pending ticket — one line each, with where you saw it (path, or
  issue) and its tags `impact: high (<category>) | low`, `probability: likely | unlikely`,
  `trivial: yes | no` (`../../github-workflow-setup/references/findings.md` › *The rule*). Record them; don't fix them here: the work queue routes them per
  `../../github-workflow-setup/references/findings.md`. Write "None" when there are none.
- **Linked issue**: `Closes #<number>`.

This skill does not merge the PR and does not review it — that's the caller's job
(`github-work-queue` spawns a separate reviewer subagent; a standalone invocation leaves it to the
user).

## Stop conditions (escalate instead of guessing)

Matches the defaults in `github-workflow-setup`'s `templates/workflow.md` (check the repo's
`docs/agents/workflow.md` for overrides):

- Tests don't stabilize after 3 attempts at the same seam.
- An acceptance criterion turns out ambiguous once you're implementing it.
- The change touches a sensitive area (per the repo's `docs/agents/workflow.md`; default auth,
  payments, infra, CI) that the brief's *Sensitive areas* field doesn't list.
- The issue doesn't actually carry `ready-for-agent`, or one of its blocking issues isn't closed
  yet.
- The lowered-bar guard (`build/lowered-bar.py`, in the local gate) stays red and the only way to
  green is to skip or delete a test, loosen a threshold or add a suppression. Fix the code instead;
  never add a `Lowered-bar:` trailer — that is the owner's call.

On any of these: stop, report what you found and why you stopped, and leave the branch/commits as
they are for a human to pick up — don't push partial work as if it were done.
