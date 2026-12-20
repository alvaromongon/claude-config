#!/usr/bin/env python3
"""PRs that reached the owner, read from GitHub with `gh api` (REST, read-only).

A merged PR "reached the owner" when the work queue escalated it: `ready-for-human` was added, on the
PR or on the issue it closes, while the PR was open. A PR opened in the window and still open at its end
was left for the owner's review. Each PR counts once. The ratio is per merged PR of the window.

Not measured: PRs the owner merged instead of the work queue. The queue merges with `gh pr merge`
through the owner's own gh login, so GitHub records the owner as `merged_by` for every PR, and a merge
leaves no other trace that tells the two apart (see docs/efficiency.md, "PRs that reached the owner").
"""
import json
import re
import subprocess

ESCALATION_LABEL = "ready-for-human"
CLOSING = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)", re.I)
BRANCH_ISSUE = re.compile(r"issue-(\d+)-")


def _get(run, endpoint: str, *params: str, paged: bool = False):
    command = ["gh", "api", endpoint, *(["--paginate", "--slurp"] if paged else []),
               *(["-X", "GET"] if params else []), *(a for p in params for a in ("-f", p))]
    pages = json.loads(run(command, capture_output=True, text=True, check=True).stdout)
    if not paged:
        return pages
    return [item for page in pages for item in (page["items"] if isinstance(page, dict) else page)]


def linked_issue(pr: dict) -> int | None:
    """The issue a PR closes: `Closes #n` in its body, else the `issue-<n>-` of its branch name."""
    found = CLOSING.search(pr.get("body") or "") or BRANCH_ISSUE.search((pr.get("head") or {}).get("ref", ""))
    return int(found.group(1)) if found else None


def escalated(events: list[dict], opened_at: str, merged_at: str) -> bool:
    """True if `ready-for-human` was added between the PR opening and its merge (ISO-8601 UTC strings)."""
    return any(e.get("event") == "labeled" and e["label"]["name"] == ESCALATION_LABEL
               and opened_at <= e["created_at"] <= merged_at for e in events)


def _left_open(repo: str, since: str | None, until: str | None, run) -> list[int]:
    created = f"created:{since}..{until}" if since and until else f"created:>={since}" if since else \
        f"created:<={until}" if until else ""
    items = _get(run, "search/issues", f"q=repo:{repo} is:pr {created}".strip(), "per_page=100", paged=True)
    end = f"{until}T23:59:59Z" if until else None
    return sorted(i["number"] for i in items if (i.get("user") or {}).get("type") != "Bot"
                  and (not i.get("closed_at") or (end is not None and i["closed_at"] > end)))


def owner_reach(repo: str, since: str | None, until: str | None, merged_prs: list[int],
                run=subprocess.run) -> dict:
    """Escalated merged PRs, PRs left open at the window's end, their union and the ratio per merged PR."""
    escalations = []
    for number in merged_prs:
        pr = _get(run, f"repos/{repo}/pulls/{number}")
        events = _get(run, f"repos/{repo}/issues/{number}/timeline", paged=True)
        issue = linked_issue(pr)
        if issue:
            events += _get(run, f"repos/{repo}/issues/{issue}/timeline", paged=True)
        if escalated(events, pr["created_at"], pr["merged_at"]):
            escalations.append(number)
    left_open = _left_open(repo, since, until, run)
    reached = sorted(set(escalations) | set(left_open))
    return {"escalated": sorted(escalations), "left_open": left_open, "reached": reached,
            "per_merged_pr": len(reached) / len(merged_prs) if merged_prs else None}
