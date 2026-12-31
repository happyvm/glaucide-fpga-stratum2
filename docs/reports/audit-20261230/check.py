# SPDX-License-Identifier: Apache-2.0
"""Recompute the archived SFD metrics and verify the TX replay offline."""
import csv
from fractions import Fraction
from pathlib import Path
from statistics import median
import sys

REPORTS = Path(__file__).resolve().parents[1]
BOARD = REPORTS / "sfd-latency-20261219"
PROFILES = ("v4_plain", "v4_cmac", "v6_plain", "v6_cmac")


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, label):
    if not ok:
        raise ValueError(label)


def board():
    sequences = set()
    seen = set()
    for summary in rows(BOARD / "summary.csv"):
        key = summary["profile"], summary["condition"]
        require(key not in seen, key)
        seen.add(key)
        samples = rows(BOARD / ("-".join(key) + "-samples.csv"))
        require(len(samples) == int(summary["sfd_count"]) == 256, key)
        seq = [int(s["sequence"]) for s in samples]
        require(seq == list(range(seq[0], seq[0] + len(seq))), key)
        require(not sequences.intersection(seq), key)
        sequences.update(seq)
        values = []
        for sample in samples:
            ticks = int(sample["ticks"])
            require(int(sample["profile"]) == PROFILES.index(key[0]), sample)
            require(0 <= ticks < 2**30, sample)
            value = Fraction(ticks * 1_000_000, 2**32)
            require(float(value) == float(sample["us"]), sample)
            values.append(value)
        values.sort()
        long = sum(v > 200 for v in values)
        # Compare integer ticks exactly and round only the published microseconds.
        expected = dict(min_us=values[0], p50_us=median(values),
                        p95_us=values[(95*len(values)-1)//100],
                        p99_us=values[(99*len(values)-1)//100],
                        max_us=values[-1], mean_us=sum(values)/len(values))
        for field, value in expected.items():
            require(round(value, 3) == Fraction(summary[field]), (key, field, value))
        require(long == int(summary["over200"]), key)
        print(*key, "p95_us", summary["p95_us"], "over200", long)
    require(seen == {(p, c) for p in PROFILES for c in ("idle", "icmp90")}, seen)


def replay(path):
    reference = REPORTS / "tx-wait-20261222" / "results.csv"
    require(path.read_bytes() == reference.read_bytes(), "TX replay changed")
    cases = rows(path)
    require(len(cases) == 50, "missing scenarios")
    for version in ("4", "6"):
        seq = [r for r in cases if (r["version"], r["cmac"], r["prev"],
               r["following"], r["following_bytes"]) == (version, "1", "6", "4", "1452")]
        require([int(r["extra_gap_ns"]) for r in seq] == list(range(0, 401, 40)), version)
        short = [int(r["extra_gap_ns"]) for r in seq if int(r["sfd"]) < 200_000]
        print("IPv" + version, "first short gap_ns", min(short), "commit_to_sfd_ns",
              int(seq[0]["sfd"]) - int(seq[0]["commit"]))


if __name__ == "__main__":
    board()
    replay(Path(sys.argv[1]))
