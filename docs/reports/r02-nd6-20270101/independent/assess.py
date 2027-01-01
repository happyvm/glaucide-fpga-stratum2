#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Return 1 if any independent resolution for the same neighbor starts too soon."""

import argparse
import csv
import sys
from pathlib import Path

from run import CASES, COLUMNS


def assess(path):
    with path.open(newline="") as stream:
        table = csv.DictReader(stream)
        assert table.fieldnames == COLUMNS
        records = list(table)
    assert len(records) == 2 * len(CASES)
    short = False
    for name in ("compact", "sfd"):
        rows = [r for r in records if r["profile"] == name]
        assert len({r["sha256"] for r in rows}) == 1
        gaps = []
        for row, case in zip(rows, CASES, strict=True):
            assert tuple(int(row[x]) for x in ("slots", "stagger", "resume_net")) == case
            a = int(row["sfd_a_net"])
            b = int(row["sfd_b_net"])
            assert int(row["learn_net"]) < a < int(row["confirm_a_net"])
            assert int(row["confirm_a_net"]) < int(row["open_b_net"]) < b
            assert int(row["expire_net"]) < int(row["admit_b_net"])
            gap = (b - a) * 20
            assert int(row["gap_ns"]) == gap
            assert row["spacing_1s"] == ("OK" if gap >= 1_000_000_000 else "BELOW")
            gaps.append(gap)
        count = sum(t < 1_000_000_000 for t in gaps)
        print(name, "traces", len(rows), "min_gap_ns", min(gaps), "short", count)
        short |= count > 0
    return int(short)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    try:
        raise SystemExit(assess(parser.parse_args().csv))
    except (AssertionError, KeyError, TypeError, ValueError, OSError, csv.Error) as exc:
        print(f"Invalid campaign: {exc!r}", file=sys.stderr)
        raise SystemExit(2) from exc
