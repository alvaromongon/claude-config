#!/usr/bin/env python3
"""Compare how many small errors the tests of each PR catch, by how its implementation started.

For every PR of --prs-csv it changes the production lines the PR adds or edits, one error at a time (a flipped
condition, a swapped operator, a dropped call...), and runs the test files the PR touches. An error is caught when a
test fails. Up to --sample errors per PR, chosen with the PR number as seed. It works in its own clone inside
--workdir, disables pushing there and publishes nothing.

    python3 mutate_tests.py --repo owner/name --workdir /tmp/mutate --prs-csv prs.csv --stage first --out first.csv

--prs-csv has the columns `pr`, `group` (`test-first`, `code-first`, `unclear`) and `first_delivery`, the commit the
first review saw. --stage picks that commit (`first`) or the last one of the PR (`merged`). With --suite, an error the
PR's own tests miss is run against the rest of the suite too. Same requirements as replay_tests.py, which it builds on.

    python3 mutate_tests.py --summary first.csv

prints the share caught by group, with a 95% bootstrap interval that resamples whole PRs, and a permutation test over
the PRs with at least 7 errors. A missed error may be harmless: they are not filtered by hand.
"""
import argparse
import csv
import json
import random
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_tests import HELPERS, Replay

FIELDS = ["pr", "group", "file", "line", "kind", "replacement", "caught", "caught_by_suite"]
MIN_ERRORS = 7


def changed_lines(diff):
    """{file: [line]} of the new side of a `git diff -U0`; a pure deletion adds none."""
    lines, current = {}, None
    for row in diff.splitlines():
        if row.startswith("+++ b/"):
            current = row[6:]
        elif row.startswith("@@") and current:
            start, _, count = row.split(" ")[2][1:].partition(",")
            lines.setdefault(current, []).extend(range(int(start), int(start) + int(count or 1)))
    return lines


def apply(text, mutant):
    """The text with the mutant in place. TypeScript counts positions in UTF-16 units."""
    raw = text.encode("utf-16-le")
    return (raw[:mutant["start"] * 2] + mutant["text"].encode("utf-16-le") + raw[mutant["end"] * 2:]).decode("utf-16-le")


def by_pr(rows, group, caught):
    prs = {}
    for r in rows:
        if r["group"] == group:
            prs.setdefault(r["pr"], []).append(caught(r))
    return prs


def share(prs):
    return sum(map(sum, prs)) / sum(map(len, prs))


def summary(rows, caught, rounds=10000, seed=1):
    """Per group: PRs, caught, total, share and interval; then the difference and its permutation p-value."""
    rng, result, boots, rates = random.Random(seed), {}, [], []
    for group in ("test-first", "code-first"):
        prs = list(by_pr(rows, group, caught).values())
        boot = [share(rng.choices(prs, k=len(prs))) for _ in range(rounds)]
        boots.append(boot)
        cut = sorted(boot)
        result[group] = {"prs": len(prs), "caught": sum(map(sum, prs)), "errors": sum(map(len, prs)), "share": share(prs),
                         "low": cut[int(rounds * 0.025)], "high": cut[int(rounds * 0.975)]}
        rates.append([sum(p) / len(p) for p in prs if len(p) >= MIN_ERRORS])
    gap = sorted(a - b for a, b in zip(*boots))
    observed, pool, extreme = statistics.mean(rates[0]) - statistics.mean(rates[1]), rates[0] + rates[1], 0
    for _ in range(rounds):
        rng.shuffle(pool)
        n = len(rates[0])
        extreme += abs(statistics.mean(pool[:n]) - statistics.mean(pool[n:])) >= abs(observed) - 1e-9
    result["gap"] = {"low": gap[int(rounds * 0.025)], "high": gap[int(rounds * 0.975)], "p": extreme / rounds,
                     "compared": [len(r) for r in rates]}
    return result


def show(rows):
    views = [("the PR's tests", lambda r: r["caught"] == "1")]
    if any(r["caught_by_suite"] for r in rows):
        views.append(("the whole suite", lambda r: "1" in (r["caught"], r["caught_by_suite"])))
    for name, caught in views:
        s = summary(rows, caught)
        for group in ("test-first", "code-first"):
            g = s[group]
            print(f"{name} | {group} | {g['prs']} PRs | {g['caught']} of {g['errors']} | {g['share']:.0%} ({g['low']:.0%}-{g['high']:.0%})")
        g = s["gap"]
        print(f"{name} | gap {g['low']:.0%} to {g['high']:.0%} | permutation p={g['p']:.3f} over {g['compared']} PRs")


class Mutate(Replay):
    def __init__(self, args):
        super().__init__(args)
        self.git("fetch", "-q", "origin", "+refs/pull/*/head:refs/pull/*")

    def passes(self, tree, files):
        setup = ["--import", f"./{self.args.setup}"] if (tree / self.args.setup).exists() else []
        sandbox = [] if self.args.allow_network else ["sandbox-exec", "-f", str(HELPERS / "offline.sb")]
        command = [*sandbox, "node", "--import", "tsx/esm", *setup, "--test", "--test-concurrency=2", *files]
        try:
            return subprocess.run(command, cwd=tree, env=self.env, capture_output=True, timeout=240).returncode == 0
        except subprocess.TimeoutExpired:
            return False

    def prepare(self, row):
        """The PR's code in a folder of its own, its test files and its sample of errors."""
        pr, head = int(row["pr"]), row["first_delivery"] if self.args.stage == "first" else f"refs/pull/{row['pr']}"
        merge = json.loads(subprocess.run(["gh", "pr", "view", str(pr), "-R", self.args.repo, "--json", "mergeCommit"],
                                          check=True, capture_output=True, text=True).stdout)["mergeCommit"]["oid"]
        base = self.git("merge-base", f"{merge}^", head).strip()
        tree = self.dir / "trees" / f"{self.args.stage}-{pr}"
        shutil.rmtree(tree, ignore_errors=True)
        tree.mkdir(parents=True)
        archive = subprocess.run(["git", "archive", head], cwd=self.clone, check=True, capture_output=True).stdout
        subprocess.run(["tar", "x", "-C", str(tree)], input=archive, check=True)
        (tree / "node_modules").symlink_to(self.modules(head))
        lines = changed_lines(self.git("diff", "-U0", "--diff-filter=AM", base, head, "--", f"{self.args.source}*.ts"))
        tests = sorted(f for f in lines if f.endswith(".test.ts"))
        errors = []
        for file, touched in lines.items():
            if not file.startswith(self.args.tests):
                command = ["node", str(HELPERS / "mutants.mjs"), str(tree / "node_modules"), str(tree / file), ",".join(map(str, touched))]
                found = json.loads(subprocess.run(command, check=True, capture_output=True, text=True).stdout)
                errors += [{**m, "file": file} for m in found]
        random.Random(pr).shuffle(errors)
        if not (self.passes(tree, tests) or self.passes(tree, tests)):  # once more: a few tests are flaky
            print(f"{pr}: skipped, its own tests fail on its own code", file=sys.stderr)
            errors = []
        print(f"{pr} {row['group']}: {min(len(errors), self.args.sample)} of {len(errors)} errors", file=sys.stderr, flush=True)
        return [(row, tree, tests, i, m) for i, m in enumerate(errors[:self.args.sample])]

    def try_error(self, job):
        row, tree, tests, i, m = job
        copy = tree.with_name(f"{tree.name}-{i}")
        shutil.copytree(tree, copy, symlinks=True)
        try:
            target = copy / m["file"]
            target.write_text(apply(target.read_text(), m))
            caught, suite = not self.passes(copy, tests), ""
            if self.args.suite and not caught:
                rest = [str(p.relative_to(copy)) for p in sorted((copy / self.args.tests).glob("*.test.ts"))]
                suite = int(not self.passes(copy, [f for f in rest if f not in tests]))
        finally:
            shutil.rmtree(copy)
        return dict(zip(FIELDS, [row["pr"], row["group"], m["file"], m["line"], m["kind"], m["text"], int(caught), suite]))

    def main(self):
        with open(self.args.prs_csv) as f:
            prs = [r for r in csv.DictReader(f) if not self.args.prs or int(r["pr"]) in self.args.prs]
        with ThreadPoolExecutor(self.args.jobs) as pool:
            jobs = [job for found in pool.map(self.prepare, prs) for job in found]
            rows = list(pool.map(self.try_error, jobs))
        with open(self.args.out, "w", newline="") as f:
            writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--summary", metavar="CSV", help="only summarize a results file")
    p.add_argument("--repo")
    p.add_argument("--workdir")
    p.add_argument("--prs-csv")
    p.add_argument("--out")
    p.add_argument("--stage", choices=["first", "merged"], default="first")
    p.add_argument("--sample", type=int, default=20)
    p.add_argument("--suite", action="store_true")
    p.add_argument("--prs", type=int, nargs="*")
    p.add_argument("--source", default="src/")
    p.add_argument("--tests", default="src/tests/")
    p.add_argument("--setup", default="src/tests/test-env.ts", help="module loaded before each test file, if it exists")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--allow-network", action="store_true")
    args = p.parse_args(argv)
    if not args.summary:
        if not all((args.repo, args.workdir, args.prs_csv, args.out)):
            p.error("--repo, --workdir, --prs-csv and --out are required")
        if not args.allow_network and not shutil.which("sandbox-exec"):
            p.error("sandbox-exec not found: pass --allow-network to run the tests with network access")
    return args


if __name__ == "__main__":
    options = parse()
    if options.summary:
        with open(options.summary) as results:
            show(list(csv.DictReader(results)))
    else:
        Mutate(options).main()
