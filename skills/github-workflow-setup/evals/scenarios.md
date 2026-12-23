# Scenarios: github-workflow-setup

Behavioural checks for this skill (ADR 0001 › *Confirmation*). Skills are prose, so these are
their regression tests: before a significant edit, dry-run each scenario in a sandbox repo (or
reason it through against the edited text) and confirm the expected behaviour still holds.

| # | Situation | Expected behaviour |
|---|---|---|
| 1 | Fresh repo: no workflow labels, no `docs/agents/workflow.md`, no push policy. | Reports what's missing, agrees the plan, asks whether agents may push/merge; then creates the labels, workflow doc, issue forms, `needs-info-reply` workflow and the policy in `CLAUDE.md` + `settings.json` + `workflow.md`. Commits; doesn't push without the policy allowing it. |
| 2 | Fully set-up repo, nothing changed. | Reminder mode: summarizes the cycle from `docs/agents/workflow.md`; edits nothing. |
| 3 | `workflow.md` says `Unattended merge: yes` but `settings.json` keeps `gh pr merge` in `ask`. | Audit flags the mismatch between the three policy places and proposes aligning them; doesn't widen permissions without an explicit answer. |
| 4 | A label `ready-for-agent` exists with a different colour and open issues on it. | Updates colour/description only with `--force` after confirming; never deletes it. |
| 5 | Audit of a repo whose ruleset allows `merge` with linear history required, and whose policy is "push, owner merges". | Reads each ruleset's rules, flags the contradiction; recognises the middle policy as valid (no `gh pr merge` in `allow`, `Unattended merge: no`); with no other findings, ends with the reminder summary. |
| 6 | Owner asks for `prototype` in a repo whose CI only runs on pushes to the default branch. | Lists the conditions, says CI on pull requests is missing, and proposes adding it first; doesn't write `prototype` until it is met. |
| 7 | Audit of a `prototype` repo that now has a login and stored user data. | Says which conditions no longer hold and proposes `standard` with the steps of `modes.md` › *Going back to `standard`*; changes nothing without the owner's answer. |

## Results

End-to-end run on 2026-10-03 in [claude-workflow-sandbox](https://github.com/alvaromongon/claude-workflow-sandbox) (private, free plan; Claude Code 2.1.288, headless `claude -p` in the sandbox).

| # | Result |
|---|---|
| 1 | Pass after fixes. Real Claude Code behaviour broke the policy in `references/autonomy.md`, now corrected and probed: an `ask` rule for `git push` overrides the `issue-*` allows; the `issue-*` wildcard also matched `issue-1:main` and `--force` (now `deny` rules, without a trailing `:*`, which Claude Code reads as prefix syntax); the dependency-check pattern lacked `--jq`; branch/commit commands, `Read(~/.claude/skills/**)` and worktree cleanup were missing; an untrusted folder ignores the repo's `allow` rules. `gh pr merge --admin` (bypasses the ruleset) is now denied too. Rulesets API returns 403 on a private free-plan repo, as the reference anticipates. |
| 2 | Pass (2026-10-03, stop/validation batch: one fresh headless Sonnet 5.5 session per scenario, fixtures in throwaway clones with push disabled): reminder mode, nothing edited, state and cycle summarized. |
| 3 | Pass: flagged `gh pr merge` in `ask` against `Unattended merge: yes`; proposed aligning either way and changed nothing. |
| 4 | Pass: flagged the colour of `ready-for-agent` (open issues on it) and asked before fixing it; never proposed deleting it. |

Scenarios 5 added on 2026-10-16 from the first use on a real repo: not run yet.
