# SPDX-License-Identifier: Apache-2.0
"""Reconcile Glaucide test identifiers without building or executing Rust."""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
import re
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HDL = ROOT / "third_party/hdl-txhdl"
REVISIONS = {
    "babda83": 960, "b0fab50": 1120, "29099c5": 1125, "755b714": 1128,
    "d9a9db8": 1016, "b9d9c52": 995, "871f744": 996, "73712ac": 996,
}
REPORTS = {"audit": 996, "roadmap": 1008, "step": 1014, "double-step": 1017, "four-step": 1023}
LONG = ("clock_disc", "trim_500_ppm_over_one_second")
TARGET = re.compile(r"^\s*Running (?:unittests )?(?:tests|src/bin)/([\w]+)\.rs ")
RESULT = re.compile(r"^test ([\w:]+)(?: - should panic)? \.\.\. (ok|ignored)$")
TEST = re.compile(r"(?m)^[ \t]*#\[test\]\s*((?:#\[[^\n]+\]\s*)*)fn (\w+)\(")
MODULE = re.compile(r'#\[path\s*=\s*"([^"]+\.rs)"\]\s*mod (\w+);')
INCLUDE = re.compile(r'include!\("([^"]+\.rs)"\)')


def archive(root, ref, paths):
    data = subprocess.check_output(["git", "archive", ref, *paths], cwd=root)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {Path(m.name): tar.extractfile(m).read().decode() for m in tar
                if m.isfile() and m.name.endswith(".rs")}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def inventory(files):
    """Expand the include! and #[path] patterns of these revisions, per target."""
    ids, ignored, visited = {}, set(), set()

    def visit(path, suite, prefix=""):
        source = files[path]
        visited.add(path)
        matches = list(TEST.finditer(source))
        check(len(matches) == source.count("#[test]"), f"unexpected Rust test syntax in {path}")
        for test in matches:
            attrs, name = test.groups()
            qual = prefix
            if path.parts[:3] == ("rtl", "src", "bin"):
                check("mod tests {" in source[:test.start()], f"unexpected test module in {path}")
                qual += "tests::"
            ident = suite, qual + name
            check(ident not in ids, f"duplicate test {ident}")
            ids[ident] = path
            if "#[ignore]" in attrs:
                ignored.add(ident)
        for sub in INCLUDE.findall(source):
            visit(path.parent / sub, suite, prefix)
        for sub, module in MODULE.findall(source):
            visit(path.parent / sub, suite, prefix + module + "::")

    for path in files:
        if path.parent in (Path("rtl/tests"), Path("rtl/src/bin")):
            visit(path, path.stem)
    unvisited = [p for p, s in files.items() if p not in visited and "#[test]" in s]
    check(not unvisited, f"unsupported test location {unvisited}")
    check(ignored == {LONG}, f"unexpected ignored tests {ignored}")
    return ids


def verify_dependency():
    pin = subprocess.check_output(["git", "show", "babda83:tools/setup.sh"], cwd=ROOT, text=True)
    ref = re.search(r"^PIN=([a-f0-9]{40})$", pin, flags=re.M)[1]
    paths = ["Cargo.toml", "tools/setup.sh", "tools/cargo"]
    subprocess.run(["git", "diff", "--exit-code", "babda83", "b0fab50", "--", *paths],
                   cwd=ROOT, check=True)
    paths = ["lib/src", "lib/macros", "lib/parts/src"]
    files = archive(HDL, ref, paths)
    counts = [sum(len(re.findall(r"(?m)^\s*#\[test\]\s*$", s)) for p, s in files.items()
                  if p.is_relative_to(folder)) for folder in paths]
    check(counts == [78, 12, 265], f"unexpected TxHDL inventory {counts}")
    print(f"TxHDL {ref}  {counts}  total {sum(counts)}")


def compare(actual, expected, label):
    check(actual == expected, f"{label} missing {sorted(expected - actual)[:5]}, "
          f"extra {sorted(actual - expected)[:5]}")


def rfc_subset(ids, expected):
    pairs = [(suite, test.split("::")[-1]) for suite, test in ids]
    names = [(s, n) for s, n in pairs if re.match(r"rfc\d+_", n)]
    selected = sum(s not in ("top_native32", "csum", "ipv4_native32") for s, _ in names)
    stats = (len(names), len({n for _, n in names}), len({n.split("_")[0] for _, n in names}), selected)
    check(stats == expected, f"unexpected RFC subset {stats}")
    if len(names) != stats[1]:
        shared = {n for s, n in names if s == "top_native32"}
        check(len(shared) == 25 and shared <= {n for s, n in names if s == "top_split32"},
              "unexpected shared RFC scenarios")
    print("RFC  instances, names, RFCs, nine suites", stats)


def cargo(ordinary, ignored):
    """Check individual results against libtest summaries and the slow rerun."""
    def read(path):
        tests = {}
        suite = None
        counts = Counter()
        for line in path.read_text().splitlines():
            if line.strip().startswith(("Running ", "Doc-tests ")):
                match = TARGET.match(line)
                suite = match[1] if match else None
            if line.startswith("test result:"):
                totals = re.match(r"test result: ok\. (\d+) passed; 0 failed; (\d+) ignored;", line)
                check(totals, f"{path} {line}")
                counts.update(dict(zip(("ok", "ignored"), map(int, totals.groups()))))
            elif line.startswith("test ") and " ... " in line:
                result = RESULT.match(line)
                check(suite and result, f"{path} unrecognized result {line}")
                ident = suite, result[1]
                check(ident not in tests, f"{path} duplicate test {ident}")
                tests[ident] = result[2]
        check(Counter(tests.values()) == counts, f"{path} incomplete or inconsistent log")
        return tests

    tests = read(ordinary)
    check({ident for ident, status in tests.items() if status == "ignored"} == {LONG},
          f"{ordinary} expected just the long clock test to be ignored")
    check(read(ignored) == {LONG: "ok"}, f"{ignored} missing rerun")
    return set(tests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", action="store_true", help="check the original five pairs of logs")
    parser.add_argument("--write", action="store_true", help="regenerate both CSVs from those logs")
    parser.add_argument("--candidate", type=Path, nargs=2, metavar=("TESTS", "SLOW"),
                        help="compare two new logs against the current source tree")
    args = parser.parse_args()
    if args.write and not args.logs:
        parser.error("--write requires --logs")
    verify_dependency()
    stages = {}
    old = {}
    for ref, total in REVISIONS.items():
        ids = inventory(archive(ROOT, ref, ["rtl/src", "rtl/tests"]))
        check(len(ids) == total, f"{ref} found {len(ids)}, expected {total}")
        stages[ref] = set(ids)
        if ref == "babda83":
            rfc_subset(ids, (166, 166, 10, 165))
        if ref == "73712ac":
            rfc_subset(ids, (303, 278, 33, 274))
        if ref == "29099c5":
            with (HERE.parent / "cosim-local-20261219/results.csv").open() as f:
                rows = list(csv.DictReader(f))
            check(len(rows) == total, f"duplicate or missing rows in replay at {ref}")
            compare({(row["suite"], row["test"]) for row in rows}, set(ids), ref)
            compare({(r["suite"], r["test"]) for r in rows if r["result"] == "IGNORED"}, {LONG}, ref)
            check(Counter(row["result"] for row in rows) == {
                "PASS": 1042, "PASS_IDLE_READY": 6, "COMPILE_ONLY": 27, "HOST_ONLY": 49, "IGNORED": 1
            }, f"unexpected replay results at {ref}")
        if ref in ("d9a9db8", "b9d9c52"):
            removed = old.keys() - ids.keys()
            check(not ids.keys() - old.keys(), f"unexpected additions in {ref}")
            kept = {(p, name) for (_, name), p in ids.items()}
            for suite, name in removed:
                check((old[suite, name], name) in kept, f"unmatched retirement {suite} {name}")
        old = ids
    local = HERE / "local.csv"
    if args.logs:
        last = stages["73712ac"]
        updates = []
        for label, total in REPORTS.items():
            folder = ROOT / "out" / f"{label}-20261230"
            data = cargo(folder / ("cargo.log" if label == "audit" else "tests.log"),
                         folder / "slow.log")
            check(len(data) == total, f"{label} found {len(data)}, expected {total}")
            if label == "audit":
                compare(data, last, label)
            else:
                for kind, delta in (("remove", last-data), ("add", data-last)):
                    updates.extend((label, kind, *pair) for pair in sorted(delta))
            last = data
        verify_csv(local, [("stage", "change", "suite", "test"), *updates], args.write)
    with local.open() as f:
        rows = list(csv.DictReader(f))
    last = stages["73712ac"].copy()
    check(all(r["stage"] in list(REPORTS)[1:] for r in rows), "unexpected local stage")
    for label, total in list(REPORTS.items())[1:]:
        for row in rows:
            if row["stage"] == label:
                ident = row["suite"], row["test"]
                if row["change"] == "remove":
                    last.remove(ident)
                else:
                    check(row["change"] == "add" and ident not in last, f"invalid delta {ident}")
                    last.add(ident)
        check(len(last) == total, f"{label} unexpected total")
        stages[label] = last.copy()
    counts = [Counter(suite for suite, _ in tests) for tests in stages.values()]
    suites = sorted(set().union(*counts))
    table = [("suite", *stages), *((s, *(n[s] for n in counts)) for s in suites),
             ("TOTAL", *map(len, stages.values()))]
    verify_csv(HERE / "suites.csv", table, args.write)
    for label, tests in stages.items():
        print(f"{label:12} {len(tests):4}")
    if args.candidate:
        files = {path.relative_to(ROOT): path.read_text() for base in ("rtl/tests", "rtl/src")
                 for path in (ROOT / base).rglob("*.rs")}
        data = cargo(*args.candidate)
        compare(data, set(inventory(files)), "working tree")
        print(f"current      {len(data):4}  +{len(data - last)} -{len(last - data)} vs four-step")


def verify_csv(path, rows, write):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    if write:
        path.write_text(buf.getvalue())
    check(path.read_text() == buf.getvalue(), f"unexpected breakdown in {path}")


if __name__ == "__main__":
    main()
