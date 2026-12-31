#!/usr/bin/env python3
"""Replay narrow, separated offset groups without using the selection model."""
import argparse
import collections
import csv
import itertools
import re
import resource
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VECTORS = "tools/golden/ntpclient/vectors/selection.txt"
NOW = 0xEC00000000000000
SECOND = 1 << 32
DISTANCE = 42949673 // 2 + 256 + 1
PEER_IDS = [0xC0000263, 0xB70A6091, 0xC6336404, 0xCB007107]


def line(tag, fields):
    return tag + " " + " ".join(f"{v & ((1 << 64) - 1):x}" for v in fields) + "\n"


def generate(stream):
    summary = collections.defaultdict(collections.Counter)
    for count, biased in [(3, 1), (3, 2), (4, 1), (4, 2), (4, 3), (4, 4)]:
        for shared, sign in itertools.product((False, True), (-1, 1)):
            mode = "shared" if shared else "distinct"
            row = summary[count, biased, mode, sign]
            for order in itertools.permutations(range(count)):
                row["cases"] += 1
                label = "".join(map(str, order))
                stream.write(f"scenario n{count}_b{biased}_{mode}_{sign}_{label} {count}\n")
                groups = {0: [], sign: []}
                ids = {}
                incumbent = None
                for slot in order:
                    row["events"] += 1
                    scale = sign if slot < biased else 0
                    groups[scale].append(slot)
                    ids[slot] = 0xC000027B if shared and scale else 0xC6336410 + slot
                    stream.write(line("stat", [NOW, slot, 1, scale * SECOND, 0, 0, 1,
                                               255, 2, 0, ids[slot], 0, 0, NOW]))
                    # Intervals are disjoint between scales and identical
                    # within each group. Positive jitter retains all ties.
                    majority = next((s for s, peers in groups.items()
                                     if 2 * len(peers) > count), None)
                    if majority is None:
                        expected = [0] * 13
                    else:
                        if incumbent is None:
                            incumbent = min(groups[majority])
                        expected = [1, incumbent, majority * SECOND, 1, DISTANCE,
                                    2, 0, ids[incumbent], 0, 0, 0, 0, NOW]
                    stream.write(line("sel", expected))
                final = "no_selection" if majority is None else ("biased" if majority else "zero")
                row[final] += 1
    return summary


def loops(stream):
    """Deliver a mutually dependent majority before the independent source."""
    summary = collections.defaultdict(collections.Counter)
    for count, sign in itertools.product((3, 4), (-1, 1)):
        for order in itertools.permutations(range(count)):
            cohort = sorted(order[:-1])
            parent, child = cohort[:2]
            honest = order[-1]
            ids = {i: PEER_IDS[parent] for i in cohort}
            ids[parent] = PEER_IDS[child]
            ids[honest] = 0xC6336410 + honest
            row = summary[count, count - 1, "mutual", sign]
            row["cases"] += 1
            label = "".join(map(str, order))
            stream.write(f"scenario mutual_{count}_{sign}_{label} {count}\n")
            for step, slot in enumerate(order[:-1] + (honest,) * 4, start=1):
                row["events"] += 1
                offset = 0 if slot == honest else sign * SECOND
                stream.write(line("stat", [NOW, slot, 1, offset, 0, 0, 1,
                                           255, 2, 0, ids[slot], 0, 0, NOW]))
                # With a previous system peer the dependent secondaries
                # vanish. The two remaining sources disagree. An empty
                # selection clears the previous peer, restoring the cohort.
                if step in (count - 1, count + 1, count + 3):
                    expected = [1, parent, sign * SECOND, 1, DISTANCE,
                                2, 0, ids[parent], 0, 0, 0, 0, NOW]
                else:
                    expected = [0] * 13
                stream.write(line("sel", expected))
            row["biased"] += 1
    return summary


def limit():
    # Reject unexpected elaboration of a larger design.
    resource.setrlimit(resource.RLIMIT_AS, (80 << 20, 80 << 20))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=Path, help="check the archived module against this top")
    opts = parser.parse_args()
    rtl = HERE / "selection.v"
    if opts.top:
        modules = re.findall(rb"^module arty_top_core_sync_engine_selection\(.*?^endmodule\n",
                             opts.top.read_bytes(), re.M | re.S)
        if modules != [rtl.read_bytes()]:
            raise SystemExit("Unexpected selection module")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / VECTORS
        path.parent.mkdir(parents=True)
        with path.open("w") as stream:
            summary = generate(stream)
            summary.update(loops(stream))
        subprocess.run(["iverilog", "-g2012", "-s", "selection_tb", "-o", "sim", rtl,
                        ROOT / "rtl/hdl/tests/selection_tb.sv"], cwd=work, preexec_fn=limit,
                       check=True, timeout=10)
        run = subprocess.run(["vvp", "sim"], cwd=work, preexec_fn=limit, check=True,
                             text=True, stdout=subprocess.PIPE, timeout=35)
        total = sum(summary.values(), collections.Counter())
        expected = f"PASS selection: {total['cases']} scenarios, {total['events']} events"
        if expected not in run.stdout.splitlines():
            raise SystemExit(run.stdout)
        print(expected, file=sys.stderr)
    output = csv.writer(sys.stdout, lineterminator="\n")
    columns = ["cases", "events", "zero", "no_selection", "biased"]
    output.writerow(["slots", "correlated_slots", "reference_ids", "bias_seconds", *columns])
    for key, row in sorted(summary.items()):
        output.writerow([*key, *(row[field] for field in columns)])


if __name__ == "__main__":
    main()
