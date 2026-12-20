#!/usr/bin/env python3
"""Classify the owner's messages in a project's Claude Code transcripts, per merged PR.

Counts the messages the owner typed in the main sessions (the same ones session_metrics.py reports as
"human messages") by what they ask for, and lists requests repeated across sessions as candidates for a
skill or a rule. The rules are keyword patterns, in the order below; a message counts in the first
category that matches. English and Spanish. Details: references/owner-messages.md.

Usage: owner_messages.py PROJECT_DIR [PROJECT_DIR...] [--since YYYY-MM-DD] [--until YYYY-MM-DD]
       [--repo OWNER/NAME | --merged N] [--json]

Transcripts and the messages stay local: only counts and the repeated request texts are printed.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import session_metrics

RULES = [  # (category, patterns); first category with a match wins
    ("r5_confirmation", [r"\bR5\b", r"(?=.*\bconfirm\w*)(?=.*\b(?:descart\w*|discard\w*))"]),
    ("r1_decision", [r"\bR1\b", r"\bdecid\w*|\bdecis\w*|\bdecision\w*", r"\bopci[oó]n\s+[a-z]\b|\boption\s+[a-z]\b"]),
    ("pivot", [r"\bpivot\w*|\bre-?refin\w*|\breplante\w*|\bcambio de plan\b"]),
    ("fix_request", [r"\bfix\b|\barregl\w*|\bcorrig\w*|\bfalla\w*|\bfailing\b|\bfailed\b|\bbroken\b|\brojo\b"]),
    ("merge_review", [r"\bmerg\w*|\bfusion\w*|\brevis\w*|\breview\w*|\baprueb\w*|\bapprov\w*|\blgtm\b"]),
]
CATEGORIES = [name for name, _ in RULES] + ["other"]
_COMPILED = [(name, [re.compile(p, re.I | re.S) for p in patterns]) for name, patterns in RULES]
KEY_WORDS = 8     # a request is identified by its first words, so a long message with a new tail still matches
MIN_WORDS = 2     # a one-word message ("ok", "sí") is a reply, not a request worth a skill
MIN_REPEATS, MIN_SESSIONS = 3, 2


def classify(text: str) -> str:
    return next((name for name, patterns in _COMPILED if any(p.search(text) for p in patterns)), "other")


def normalize(text: str) -> str:
    """The request without what changes between PRs: case, URLs, numbers, '#', extra spaces."""
    text = re.sub(r"https?://\S+", " ", text.lower())
    text = re.sub(r"[#\d]+", " ", text)
    return " ".join(text.split()[:KEY_WORDS])


def classify_projects(project_dirs: list[Path], since: str | None = None, until: str | None = None,
                      merged_prs: int | None = None) -> dict:
    by_category: Counter = Counter({name: 0 for name in CATEGORIES})
    requests: dict[str, list[str]] = defaultdict(list)  # normalized request -> the session of each message
    for project in project_dirs:
        for path in sorted(Path(project).glob("*.jsonl")):
            for _, text in session_metrics.Transcript(path, since, until).human_texts:
                by_category[classify(text)] += 1
                key = normalize(text)
                if len(key.split()) >= MIN_WORDS:
                    requests[key].append(path.stem)
    total = sum(by_category.values())
    repeated = [{"request": key, "count": len(sessions), "sessions": len(set(sessions))}
                for key, sessions in requests.items()
                if len(sessions) >= MIN_REPEATS and len(set(sessions)) >= MIN_SESSIONS]
    return {
        "total": total,
        "by_category": dict(by_category),
        "share_pct": {name: round(100 * n / total, 1) if total else 0.0 for name, n in by_category.items()},
        "per_merged_pr": ({name: round(n / merged_prs, 2) for name, n in {**by_category, "total": total}.items()}
                          if merged_prs else None),
        "repeated": sorted(repeated, key=lambda r: (-r["count"], r["request"])),
    }


def render_markdown(result: dict, merged_prs: int | None) -> str:
    per_pr = f" ({result['per_merged_pr']['total']:.2f} per merged PR, {merged_prs} merged)" \
        if result["per_merged_pr"] else ""
    lines = ["# Owner messages (measured: keyword rules, first match wins)", "",
             f"Owner messages: {result['total']}{per_pr}", "", "| Category | Messages | % | Per merged PR |",
             "|---|---|---|---|"]
    for name in CATEGORIES:
        per = f"{result['per_merged_pr'][name]:.2f}" if result["per_merged_pr"] else "n/a"
        lines.append(f"| {name} | {result['by_category'][name]} | {result['share_pct'][name]:.1f}% | {per} |")
    lines += ["", f"## Repeated across sessions (≥ {MIN_REPEATS} times, ≥ {MIN_SESSIONS} sessions): skill/rule candidates", ""]
    lines += [f"- {r['count']}× in {r['sessions']} sessions: \"{r['request']}\"" for r in result["repeated"]] \
        or ["- none"]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("projects", nargs="+", type=Path, help="folders under ~/.claude/projects")
    parser.add_argument("--since", help="first day to include (YYYY-MM-DD)")
    parser.add_argument("--until", help="last day to include (YYYY-MM-DD)")
    parser.add_argument("--repo", help="owner/name: merged PRs in the window are read from GitHub with gh")
    parser.add_argument("--merged", type=int, help="number of merged PRs in the window (instead of --repo)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    missing = [str(p) for p in args.projects if not p.is_dir()]
    if missing:
        parser.error(f"no such project folder: {', '.join(missing)}")
    merged = len(session_metrics.merged_on_github(args.repo, args.since, args.until)) if args.repo else args.merged
    result = classify_projects(args.projects, args.since, args.until, merged)
    print(json.dumps(result, indent=2) if args.json else render_markdown(result, merged), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
