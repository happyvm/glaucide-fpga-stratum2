# SPDX-License-Identifier: Apache-2.0
"""Replay existing Rust tests and export LLVM counts by cohort. See coverage.md."""
import concurrent.futures
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
FIELDS = ("lines", "branches")


def artifacts(directory):
    tests = {}
    finished = False
    for line in (directory / "artifacts.jsonl").read_text().splitlines():
        item = json.loads(line)
        if item["reason"] == "build-finished":
            finished = item["success"]
        if item.get("executable") and item["profile"]["test"]:
            name = item["target"]["name"]
            if name in tests:
                raise RuntimeError(f"duplicate target {name}")
            tests[name] = item["executable"]
    if not finished or not {"clock_disc", "security_robustness", "top_split32"} <= tests.keys():
        raise RuntimeError("incomplete test build")
    return tests


def programs(directory):
    items = map(json.loads, (directory / "artifacts.jsonl").read_text().splitlines())
    return {i["target"]["name"]: i["executable"] for i in items
            if i.get("executable") and not i["profile"]["test"]}


def generator_cases(out, executable):
    work = out / "cli"
    work.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        keys = Path(tmp) / "public.keys"
        keys.write_text("1 AES128 HEX:00000000000000000000000000000001\n")
        client = ["--with-client", "--native32"]
        split = [*client, "--split-clocks"]
        mixed = [*split, "--fr-upstream", f"--cmac-server-keys={keys}"]
        cases = [[], client, split, [*split, "--aconet-upstream"], mixed]
        for mode in ("--stock-channels", "--full-metadata", "--full-selection-queues"):
            cases.append([*mixed, mode])
        for i, args in enumerate(cases):
            env = dict(os.environ, LLVM_PROFILE_FILE=str(work / f"{i}-%m.profraw"))
            dest = Path(tmp) / str(i)
            subprocess.run([executable, dest, *args], env=env, check=True,
                           stdout=subprocess.DEVNULL)
            if not (dest / "arty_top.v").stat().st_size:
                raise RuntimeError("empty output")


def replay(out, tests):
    def run(task):
        name, part, case = task
        work = out / name
        args = [tests[name], "--include-ignored", "--test-threads=1"]
        if case:
            args.extend(["--exact", case])
        env = dict(os.environ, LLVM_PROFILE_FILE=str(work / f"{part}-%m.profraw"))
        path = work / f"{part}.log"
        with path.open("w") as log:
            subprocess.run(args, cwd=ROOT / "rtl", env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True)
        match = re.search(r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;",
                          path.read_text())
        if not match or not list(work.glob(f"{part}-*.profraw")):
            raise RuntimeError(f"missing result or profile for {task}")
        if case and int(match[1]) != 1:
            raise RuntimeError(f"test filter did not match {task}")
        print(name, match[1], case, flush=True)
        return int(match[1])

    out.mkdir()
    tasks = []
    for name in sorted(tests):
        (out / name).mkdir()
        env = dict(os.environ, LLVM_PROFILE_FILE=str(out / "listing" / f"{name}-%m.profraw"))
        listing = subprocess.check_output([tests[name], "--list"], cwd=ROOT / "rtl",
                                          env=env, text=True)
        cases = [line[:-6] for line in listing.splitlines() if line.endswith(": test")]
        tasks.extend((name, i, case) for i, case in enumerate(cases or [""]))
    tasks.sort(key=lambda t: (not ("trim_500_ppm" in t[2] or "gigabit" in t[2]
                                  or t[0] == "security_robustness"), t[1], t[0]))
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        print("passed", sum(pool.map(run, tasks)), flush=True)


def source_counts(exe, raw, profile):
    # A profile belongs to its own binary. Merging unrelated generic instances
    # before export can make LLVM drop records with different function hashes.
    flag = "-empty-profile"
    if raw:
        subprocess.run(["llvm-profdata", "merge", "-sparse", *raw, "-o", profile], check=True)
        flag = f"-instr-profile={profile}"

    def export(*options):
        command = ["llvm-cov", "export", flag, f"-object={exe}", "-num-threads=2",
                   *options, "--sources", str(ROOT / "rtl/src")]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, check=True, text=True)
        if result.stderr:
            raise RuntimeError(f"{exe}: {result.stderr}")
        return result.stdout

    def relative(filename):
        return str(Path(filename).relative_to(ROOT / "rtl/src"))

    points = {}
    for entry in export("-format=lcov").splitlines():
        if entry.startswith("SF:"):
            filename = relative(entry[3:])
        if entry.startswith("DA:"):
            line, count, *_ = entry[3:].split(",")
            key = (filename, "lines", int(line))
            points[key] = points.get(key, False) or int(count) > 0
    data = json.loads(export("-skip-functions"))["data"][0]
    for row in data["files"]:
        filename = relative(row["filename"])
        for branch in row["branches"]:
            for side, value in zip(("true", "false"), branch[4:6]):
                key = (filename, "branches", *branch[:4], side)
                points[key] = points.get(key, False) or value > 0
    return points


def report(out, tests):
    totals = {}
    hits = {name: set() for name in ("security_robustness", "top_split32", "all", "all_cli")}
    runs = []
    for name in sorted(tests):
        raw = sorted((out / name).glob("*.profraw"))
        listed = subprocess.check_output(
            [tests[name], "--list"], cwd=ROOT / "rtl", text=True,
            env=dict(os.environ, LLVM_PROFILE_FILE=str(out / "listing" / f"{name}-%m.profraw")))
        count = sum(line.endswith(": test") for line in listed.splitlines())
        if len(raw) != max(1, count):
            raise RuntimeError(f"incomplete profiles for {name}")
        for part in range(max(1, count)):
            text = (out / name / f"{part}.log").read_text()
            if f"test result: ok. {int(count > 0)} passed; 0 failed; 0 ignored;" not in text:
                raise RuntimeError(f"unverified test {name}/{part}")
        runs.append((name, tests[name], raw))
    for name, exe in programs(out.parent).items():
        raw = sorted((out / "cli").glob("*.profraw")) if name == "top_gen" else []
        if name == "top_gen" and len(raw) != 8:
            raise RuntimeError("missing generator runs")
        runs.append((f"bin-{name}", exe, raw))
    for name, exe, raw in runs:
        points = source_counts(exe, raw, out / f"{name}.profdata")
        for key, seen in points.items():
            totals.setdefault(key[:2], set()).add(key)
            if seen:
                hits["all_cli"].add(key)
                if name in tests:
                    hits["all"].add(key)
                    if name in ("top_split32", "security_robustness"):
                        hits[name].add(key)
    with (out / "counts.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["cohort", "source"] +
                        [f"{kind}_{key}" for kind in FIELDS for key in ("covered", "count")])
        for group, covered in hits.items():
            with (out / f"{group}.missing").open("w") as missed:
                for filename in sorted({k[0] for k in totals}):
                    counts = []
                    for kind in FIELDS:
                        points = totals.get((filename, kind), set())
                        counts.extend([len(points & covered), len(points)])
                        for key in sorted(points - covered):
                            print(*key, file=missed)
                    writer.writerow([group, f"rtl/src/{filename}", *counts])


if __name__ == "__main__":
    directory = Path(sys.argv[1]).resolve()
    results = directory / "results"
    targets = artifacts(directory)
    if sys.argv[2:] == ["run"]:
        replay(results, targets)
        generator_cases(results, programs(directory)["top_gen"])
    elif sys.argv[2:] == ["report"]:
        report(results, targets)
    else:
        raise SystemExit("usage: coverage.py BUILD_DIRECTORY run|report")
