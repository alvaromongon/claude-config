#!/usr/bin/env python3
"""Replay merged PRs: do the tests each one adds or changes fail without its change?

For every merged PR that is not a bot's and changes production code and tests, it runs the PR's test files twice:
on the base code with only the PR's tests folder on top, and on the PR's own code. It only measures: it works in its
own clone inside --workdir, disables pushing there and publishes nothing.

    python3 replay_tests.py --repo owner/name --workdir /tmp/replay [--since 2026-12-27] [--prs 100 198]

For npm repositories whose tests run on node:test through tsx, merged by squash. Needs git, gh, node and npm. Tests
run without network through macOS's sandbox-exec; elsewhere pass --allow-network. Results: a table on stdout, and
<workdir>/out/<pr>.json with each test. Seconds are those of the base run with the other jobs running.

Outcomes: `assertion`, a changed test fails on an assertion; `error`, only because the code throws; `load`, only
because a module or symbol doesn't exist yet; `none`, nothing fails, to read by hand (a refactor?); `invalid`, it could
not run or no changed test passes on the PR's own code. Read `load` too: it says little about the behaviour.
"""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

HELPERS = Path(__file__).resolve().parent / "replay"
CANCELLED = "test did not finish before its parent"


def group(changes, source, tests):
    """`replay`, `no-tests` or `no-production` for a PR's [(status, path)]."""
    if not any(p.startswith(source) and not p.startswith(tests) for _, p in changes):
        return "no-production"
    return "replay" if test_files(changes, tests) else "no-tests"


def test_files(changes, tests):
    return [p for s, p in changes if p.startswith(tests) and p.endswith(".test.ts") and s[0] != "D"]


def hunks(diff):
    """Line ranges a `git diff -U0` touches on the new side; a pure deletion touches the lines around it."""
    found = re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M)
    return [(int(a), int(a) + int(n or 1) - 1) if n != "0" else (int(a), int(a) + 1) for a, n in (m.groups() for m in found)]


def failure_kind(event):
    """`assertion`, `error` or `load` for a failed test event of the reporter."""
    if event.get("code") == "ERR_ASSERTION":
        return "assertion"
    if event["name"].endswith(".test.ts") or event.get("msg", "").startswith(CANCELLED):
        return "load"
    return "load" if event.get("ename") in ("TypeError", "ReferenceError", "SyntaxError") else "error"


def outcome(base, own):
    """The PR's outcome from its test rows on the base code and on its own code."""
    own_failures = {(r["file"], r["name"]) for r in own if not r["ok"]}
    if not any(r["ok"] and r["changed"] for r in own):
        return "invalid"
    failed = [r for r in base if not r["ok"] and (r["file"], r["name"]) not in own_failures]
    kinds = {r["kind"] for r in failed if r["changed"] or r["name"].endswith(".test.ts")}
    return next((k for k in ("assertion", "error", "load") if k in kinds), "none")


class Replay:
    def __init__(self, args):
        self.args, self.dir = args, Path(args.workdir).resolve()
        self.clone = self.dir / "clone"
        for name in ("out", "trees", "modules", "home"):
            (self.dir / name).mkdir(parents=True, exist_ok=True)
        if not self.clone.exists():
            subprocess.run(["gh", "repo", "clone", args.repo, str(self.clone), "--", "-q"], check=True)
        self.git("remote", "set-url", "--push", "origin", "no-push")
        self.git("fetch", "-q", "origin")
        # A clean environment: no tokens reach the tests.
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.dir / "home"), "LANG": "en_US.UTF-8",
                    "TMPDIR": os.environ.get("TMPDIR", "/tmp")}

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.clone, check=True, capture_output=True, text=True).stdout

    @contextmanager
    def lock(self, name):
        with open(self.dir / f"{name}.lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    def changes(self, commit):
        lines = self.git("diff", "--name-status", "-M", f"{commit}^", commit).splitlines()
        return [(line.split("\t")[0], line.split("\t")[-1]) for line in lines]

    def modules(self, commit):
        """node_modules for the commit's lock file, installed once per lock."""
        lock = self.git("show", f"{commit}:package-lock.json")
        d = self.dir / "modules" / hashlib.sha256(lock.encode()).hexdigest()[:12]
        with self.lock("modules"):
            if not (d / "done").exists():
                d.mkdir(exist_ok=True)
                (d / "package-lock.json").write_text(lock)
                (d / "package.json").write_text(self.git("show", f"{commit}:package.json"))
                subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=d, check=True, capture_output=True)
                (d / "done").touch()
        return d / "node_modules"

    @contextmanager
    def tree(self, name, commit, tests_from=None):
        d = self.dir / "trees" / name
        with self.lock("trees"):
            if d.exists():
                self.git("worktree", "remove", "--force", "--force", str(d))
            self.git("worktree", "add", "--detach", str(d), commit)
        try:
            if tests_from:
                shutil.rmtree(d / self.args.tests, ignore_errors=True)
                self.git("checkout", tests_from, "--", self.args.tests, cwd=d)
            (d / "node_modules").symlink_to(self.modules(commit))
            yield d
        finally:
            with self.lock("trees"):
                self.git("worktree", "remove", "--force", "--force", str(d))

    def run(self, tree, files):
        """Runs the test files; returns (seconds, events), or (seconds, None) on a timeout."""
        setup = ["--import", f"./{self.args.setup}"] if (tree / self.args.setup).exists() else []
        sandbox = [] if self.args.allow_network else ["sandbox-exec", "-f", str(HELPERS / "offline.sb")]
        command = [*sandbox, "node", "--import", "tsx/esm", *setup, "--test", "--test-concurrency=4",
                   f"--test-reporter={HELPERS / 'reporter.mjs'}", "--test-reporter-destination=stdout", *files]
        start = time.time()
        try:
            done = subprocess.run(command, cwd=tree, env=self.env, capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            return 600.0, None
        return round(time.time() - start, 2), [json.loads(x) for x in done.stdout.splitlines() if x.startswith('{"t":"test:')]

    def changed_tests(self, commit, tree, files):
        """Per file, a pattern for the name of each test() or it() the PR's diff touches."""
        command = ["node", str(HELPERS / "spans.mjs"), str(tree / "node_modules"), *files]
        spans = json.loads(subprocess.run(command, cwd=tree, check=True, capture_output=True, text=True).stdout)
        touched = {f: hunks(self.git("diff", "-U0", "-M", f"{commit}^", commit, "--", f)) for f in files}
        return {f: [s["rx"] for s in spans[f] if any(a <= s["end"] and z >= s["line"] for a, z in touched[f])] for f in files}

    @staticmethod
    def rows(events, tree, changed):
        rows = []
        for e in events:
            if e.get("kind") == "suite" or e.get("ftype") == "subtestsFailed":
                continue
            file = os.path.relpath(os.path.realpath(tree / (e.get("file") or "")), os.path.realpath(tree))
            ok = e["t"] == "test:pass"
            rows.append({"file": file, "name": e["name"], "ok": ok, "kind": None if ok else failure_kind(e),
                         "changed": any(re.search(rx, e["name"]) for rx in changed.get(file, ())), "msg": e.get("msg")})
        return rows

    def replay(self, pr):
        number, commit = pr["number"], pr["mergeCommit"]["oid"]
        result = {"number": number, "title": pr["title"], "seconds": 0, "base": [], "own": []}
        try:
            files = test_files(self.changes(commit), self.args.tests)
            with self.tree(f"{number}-base", f"{commit}^", commit) as base, self.tree(f"{number}-own", commit) as own:
                changed = self.changed_tests(commit, own, files)
                result["seconds"], on_base = self.run(base, files)
                _, on_own = self.run(own, files)
                if on_base is None or on_own is None:
                    raise RuntimeError("timeout")
                result["base"], result["own"] = self.rows(on_base, base, changed), self.rows(on_own, own, changed)
            result["outcome"] = outcome(result["base"], result["own"])
        except (subprocess.CalledProcessError, RuntimeError) as err:
            result.update(outcome="invalid", reason=f"{err} {getattr(err, 'stderr', '') or ''}".strip())
        (self.dir / "out" / f"{number}.json").write_text(json.dumps(result, indent=1))
        print(f"done {number}: {result['outcome']}", file=sys.stderr, flush=True)
        return result

    def merged(self):
        out = subprocess.run(["gh", "pr", "list", "-R", self.args.repo, "--state", "merged", "--limit", "1000", "--json",
                              "number,title,author,mergeCommit,mergedAt"], check=True, capture_output=True, text=True).stdout
        return [p for p in json.loads(out) if not p["author"]["is_bot"] and p["mergedAt"] >= self.args.since
                and (not self.args.prs or p["number"] in self.args.prs)]

    def main(self):
        groups = {}
        for pr in sorted(self.merged(), key=lambda p: p["number"]):
            groups.setdefault(group(self.changes(pr["mergeCommit"]["oid"]), self.args.source, self.args.tests), []).append(pr)
        with ThreadPoolExecutor(self.args.jobs) as pool:
            results = list(pool.map(self.replay, groups.get("replay", [])))
        print("| PR | Title | Outcome | Seconds |\n|---|---|---|---|")
        for r in results:
            print(f"| #{r['number']} | {r['title'].replace('|', chr(92) + '|')} | {r['outcome']} | {r['seconds']} |")
        print("\nPRs:", {k: len(v) for k, v in groups.items()}, "\nOutcomes:", dict(Counter(r["outcome"] for r in results)))
        print("Without tests:", [p["number"] for p in groups.get("no-tests", [])])


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", required=True)
    p.add_argument("--workdir", required=True)
    p.add_argument("--since", default="", help="only PRs merged on or after this date (YYYY-MM-DD)")
    p.add_argument("--prs", type=int, nargs="*")
    p.add_argument("--source", default="src/")
    p.add_argument("--tests", default="src/tests/")
    p.add_argument("--setup", default="src/tests/test-env.ts", help="module loaded before each test file, if it exists")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--allow-network", action="store_true")
    args = p.parse_args(argv)
    if not args.allow_network and not shutil.which("sandbox-exec"):
        p.error("sandbox-exec not found: pass --allow-network to run the tests with network access")
    return args


if __name__ == "__main__":
    Replay(parse()).main()
