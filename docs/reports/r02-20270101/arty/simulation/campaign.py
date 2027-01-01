# SPDX-License-Identifier: Apache-2.0
"""Replay S01 and mixed requests at the simulated MII pins of both R02 tops."""

import argparse
import csv
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

TURN = Path(__file__).resolve().parents[3] / "s01-turn-20270101"
sys.path.insert(0, str(TURN))
import measure
from replay_cases import cases, locked_jobs


def jobs():
    for job in locked_jobs():
        yield "s01", job
    kinds = ["ntp4", "signed6", "signed4", "ntp6"] * 4
    echoes = ["long6", "long4"] * 8
    plans = {
        "steady": kinds,
        "echo": [s for pair in zip(echoes, kinds) for s in pair],
        "busy": ["nd"] * 770 + kinds[:8] + ["arp", "short4", "short6"] + kinds[8:],
        "spaced": [s for kind in kinds for s in (kind, 2000)],
    }
    for phase in (1, 8, 19, 30):
        for label, plan in plans.items():
            yield label, (f"lock-blend-{label}-p{phase}", ["learn"] + plan, -1, phase)


def main(work, read_only):
    suite = list(jobs())
    if not read_only:
        for profile in ("compact", "sfd"):
            with ThreadPoolExecutor(3) as pool:
                list(pool.map(lambda item: cases.run(work / profile, item[1]), suite))

    with (TURN / "locked/latency.csv").open() as stream:
        reference = {r[0]: r[1:] for r in csv.reader(stream) if r[0].endswith("-after")}
    assert len(reference) == 64 and len(suite) == 80
    groups = defaultdict(list)
    frames = 0
    for label, job in suite:
        name, plan, _, _ = job
        lines = measure.read(work / "compact", name)
        assert lines == measure.read(work / "sfd", name), name
        values, _, count = measure.parse(lines, job)
        frames += count
        if label == "s01":
            row = measure.row(name, values.values())
            assert list(map(str, row[1:])) == reference[name + "-after"], name
        for index, value in values.items():
            assert abs(value[2]) < 100
            groups[label, "all"].append(value)
            groups[label, plan[index]].append(value)
    assert frames == 53380 and sum(len(v) for (k, p), v in groups.items() if p == "all") == 768

    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("load profile replies p50_ns p95_ns max_ns p50_rx_commit_ns "
                 "p50_commit_tx_ns min_t3_pin_ns max_t3_pin_ns".split())
    for (label, profile), values in sorted(groups.items()):
        delays = sorted(v[0] for v in values)
        pins = [v[2] for v in values]
        n = len(delays)
        out.writerow([label, profile, n, median(delays), delays[(95*n-1)//100], delays[-1],
                      median(v[3] for v in values), median(v[0]-v[3] for v in values),
                      min(pins), max(pins)])


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--read-only", action="store_true", help="reuse both sets of saved events")
    args = parser.parse_args()
    main(args.work.resolve(), args.read_only)
