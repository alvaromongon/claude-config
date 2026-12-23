# Cloud sessions

How the `github-*` skills run in a Claude Code cloud session, where they differ from the owner's
computer. Read it when `gh` answers `GitHub GraphQL is not available from Claude Code sessions`:
most `gh issue`, `gh pr`, `gh label` and `gh repo` commands use GraphQL and fail there, while
`gh api` (REST) works. Everywhere else keep the commands as the skills write them.

## Loading this configuration

A cloud session doesn't read the owner's `~/.claude`. Add this setup script to the cloud
environment (its settings › *Setup script*):

```bash
#!/bin/bash
# Load the owner's Claude Code config (skills and global CLAUDE.md) into ~/.claude.
src=$(mktemp -d)
if git clone -q --depth 1 https://github.com/alvaromongon/claude-config "$src"; then
  mkdir -p ~/.claude/skills
  cp "$src/CLAUDE.md" ~/.claude/
  cp -R "$src/docs" ~/.claude/
  cp -R "$src/skills/." ~/.claude/skills/
fi
rm -rf "$src"
exit 0
```

The environment caches the result for about two days, so a change merged here can take that long to
arrive. To have it now, run the script's commands in the session: new skills load without a restart.

## REST equivalents

`gh` fills in `{owner}/{repo}` from the checkout. Lists return at most 100 items: repeat with
`&page=2`, `&page=3`… until a page comes back with fewer than 100. In REST a pull request is also an
issue, so filter it out of issue lists. Pass a body from a file with `-F body=@<file>`.

| Skills say | In the cloud |
|---|---|
| `gh issue list --label <l> --state open` | `gh api "repos/{owner}/{repo}/issues?labels=<l>&state=open&per_page=100" --jq '.[] \| select(.pull_request == null) \| {number, title, labels: [.labels[].name], milestone: .milestone.number}'` |
| `gh issue list` of one milestone | The same with `milestone=<number>`; numbers: `gh api "repos/{owner}/{repo}/milestones?state=all" --jq '.[] \| {number, title}'` |
| `gh issue view <n>` | `gh api repos/{owner}/{repo}/issues/<n>`; comments: `…/issues/<n>/comments?per_page=100` |
| `gh issue create` | `gh api repos/{owner}/{repo}/issues -f title=… -F body=@<file> -f 'labels[]=<l>' -F milestone=<number>` |
| `gh issue edit <n> --body` | `gh api -X PATCH repos/{owner}/{repo}/issues/<n> -F body=@<file>` |
| `gh issue edit <n> --add-label` | `gh api repos/{owner}/{repo}/issues/<n>/labels -f 'labels[]=<l>'` |
| `gh issue edit <n> --remove-label` | `gh api -X DELETE repos/{owner}/{repo}/issues/<n>/labels/<l>` |
| `gh issue comment <n>`, `gh pr comment <n>` | `gh api repos/{owner}/{repo}/issues/<n>/comments -F body=@<file>` |
| `gh issue close <n>` | `gh api -X PATCH repos/{owner}/{repo}/issues/<n> -f state=closed -f state_reason=completed` (`not_planned` for `wontfix`) |
| `gh label list`, `gh label create` | `gh api "repos/{owner}/{repo}/labels?per_page=100" --jq '.[].name'`; `gh api repos/{owner}/{repo}/labels -f name=… -f color=… -f description=…` |
| Linked PR of an issue (`closedByPullRequestsReferences`) | Open PRs whose branch or body names it: `gh api "repos/{owner}/{repo}/pulls?state=open&per_page=100" --jq '.[] \| select((.head.ref \| startswith("issue-<n>-")) or ((.body // "") \| test("(?i)(close[sd]?\|fix(e[sd])?\|resolve[sd]?) #<n>\\b"))) \| .number'` |
| `gh pr create` | Push the branch, then `gh api repos/{owner}/{repo}/pulls -f title=… -f head=<branch> -f base=<default branch> -F body=@<file>` |
| `gh pr view <n>` (`headRefOid`, `mergeable`) | `gh api repos/{owner}/{repo}/pulls/<n> --jq '{sha: .head.sha, branch: .head.ref, mergeable}'`. `mergeable: false` is `CONFLICTING`; `null` means GitHub is still working it out: ask again |
| `gh pr view <n> --json files` | `gh pr diff <n> --name-only` works as is, and so does `gh pr diff <n>` |
| `gh pr checkout <n>` | `git fetch origin <branch> && git checkout <branch>` |
| `gh pr checks <n> --watch` | `gh api "repos/{owner}/{repo}/commits/<head sha>/check-runs?per_page=100" --jq '.check_runs[] \| [.name, .status, .conclusion] \| @tsv'` until every line is `completed`; green when each conclusion is `success`, `neutral` or `skipped`. No lines a minute after the push means no checks |
| `gh pr merge <n> --squash` | `gh api -X PUT repos/{owner}/{repo}/pulls/<n>/merge -f merge_method=squash -f sha=<head sha>`; `sha` makes GitHub refuse if the branch moved since the check |

The dependency commands of `dependencies.md` are already REST.

## What else changes

- **Permissions**: the repo's `allow` rules cover `gh pr merge` and the like, not `gh api`, and a
  generic `gh api` stays out of them (`autonomy.md`). An unattended run in the cloud therefore needs
  the session in auto mode. The repo's push policy and `Unattended merge` apply all the same: a
  command being possible here doesn't make it allowed.
- **Branches**: a cloud session is usually told to push to one branch only. Before the first ticket,
  the owner has to confirm that the session may push `issue-*` branches; without it, stop and ask.
- **Merged branches** can't be deleted from there: leave them, and say so in the report.
- **Subagents** don't inherit this: whoever dispatches one from a cloud session tells it, in the
  prompt, to read this file first.
