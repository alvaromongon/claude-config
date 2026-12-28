#!/usr/bin/env python3
"""Did each implementation start with a test or with the code? Read from local Claude Code transcripts.

An implementation is a transcript that creates an `issue-<n>` branch. Its edits are found by tool (Write, Edit) or, for
shell commands, by pattern: a command that writes and names a file under src/. Prints a CSV: the pull request that closes
the issue, `test-first` (`seen_failing` says whether a test run failed before the code), `code-first`, or `unclear` when
one command writes both. Approximate: check by hand what matters. Prints no transcript text.

    python3 first_edit.py --repo owner/name ~/.claude/projects/<project folder> [...]
"""
import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

BRANCH = re.compile(r"(?:checkout -b|switch -c)\s+issue-(\d+)")
WRITES = re.compile(r"cat\s*>|sed -i|write_text|writeFileSync|open\([^)]*[\"']w|\.write\(|tee |git apply|perl -\S*i|apply_patch|>\s*\S+\.ts")
PATHS = re.compile(r"[\w./-]*(?:src|tests?)/[\w./-]*\.(?:ts|js)")
RUNS = re.compile(r"npm (run )?(test|check)|--test|tsx")
FAILS = re.compile(r"(ℹ|#) fail [1-9]|not ok|✖|error TS")


def edited(call):
    """The files a tool call writes."""
    if call["tool"] in ("Write", "Edit", "MultiEdit"):
        return [call["input"].get("file_path", "")]
    command = str(call["input"].get("command", ""))
    return PATHS.findall(command) if call["tool"] == "Bash" and WRITES.search(command) else []


def is_test(path):
    return bool(re.search(r"tests?/|\.test\.", path))


def classify(calls):
    """(group, seen failing) of an implementation's tool calls, or None if it doesn't write both tests and code."""
    test = code = red = None
    for i, call in enumerate(calls):
        files = edited(call)
        if test is None and any(is_test(f) for f in files):
            test = i
        if code is None and any("src/" in f and not is_test(f) for f in files):
            code = i
        if red is None and test is not None and RUNS.search(str(call["input"].get("command", ""))) and FAILS.search(call["result"]):
            red = i
    if test is None or code is None:
        return None
    if test == code:
        return "unclear", False
    return ("test-first", red is not None and red < code) if test < code else ("code-first", False)


def text(content):
    return content if isinstance(content, str) else " ".join(b.get("text") or "" for b in content or [] if isinstance(b, dict))


def calls_of(transcript):
    calls = {}
    for line in transcript.read_text().splitlines():
        try:
            content = (json.loads(line).get("message") or {}).get("content")
        except (json.JSONDecodeError, AttributeError):
            continue
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                calls.setdefault(block["id"], {"tool": block["name"], "input": block["input"], "result": ""})
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in calls:
                calls[block["tool_use_id"]]["result"] = text(block.get("content"))
    return list(calls.values())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", required=True)
    p.add_argument("projects", nargs="+", type=Path)
    args = p.parse_args()
    listed = subprocess.run(["gh", "pr", "list", "-R", args.repo, "--state", "merged", "--limit", "1000", "--json",
                             "number,closingIssuesReferences"], check=True, capture_output=True, text=True).stdout
    closes = {i["number"]: pr["number"] for pr in json.loads(listed) for i in pr["closingIssuesReferences"]}
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["pr", "group", "seen_failing"])
    rows = set()
    for transcript in (f for project in args.projects for f in project.expanduser().rglob("agent-*.jsonl")):
        calls = calls_of(transcript)
        branch = next(filter(None, (BRANCH.search(str(c["input"].get("command", ""))) for c in calls)), None)
        group = classify(calls) if branch else None
        if group and int(branch[1]) in closes:
            rows.add((closes[int(branch[1])], group[0], int(group[1])))
    out.writerows(sorted(rows))


if __name__ == "__main__":
    main()
