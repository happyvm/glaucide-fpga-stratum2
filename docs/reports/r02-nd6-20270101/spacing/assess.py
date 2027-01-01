#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Enforce NS spacing and service order on the MII trace, independently."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from measure import CASES, SECOND


def assess(path):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    problems = False
    for profile in ("compact", "sfd"):
        traces = [r for r in rows if r["profile"] == profile]
        assert len(traces) == len(CASES)
        assert len({r["sha256"] for r in traces}) == 1
        counts = Counter()
        minimum = None
        for row, (slots, order, phase, pause) in zip(traces, CASES, strict=True):
            actual = tuple(int(row[x]) for x in ("slots", "after_ns_end", "phase_ns", "pause_ns"))
            assert actual == (slots, order, phase, pause * 40)
            assert int(row["restart_ns"]) - int(row["stop_ns"]) == actual[-1]
            first, second, third = (int(row[f"sfd{i}_ns"]) for i in (1, 2, 3))
            gaps = (second - first, third - second)
            assert min(gaps) > 0
            assert gaps == (int(row["gap12_ns"]), int(row["gap23_ns"]))
            minimum = min(gaps) if minimum is None else min(minimum, *gaps)
            short = min(gaps) < SECOND
            assert row["spacing_1s"] == ("BELOW" if short else "OK")
            timeout = int(row["timeout_ns"])
            seen = sum(t < timeout for t in (first, second, third))
            assert int(row["sfds_before_timeout"]) == seen
            early = seen < 3
            counts["gaps"] += sum(gap < SECOND for gap in gaps)
            counts["short"] += short
            counts["early"] += early
            counts["either"] += short or early
        assert len(rows) == 2 * len(CASES)
        problems |= counts["either"] > 0
        print(profile, "traces", len(traces), "min_gap_ns", minimum,
              "short_gaps", counts["gaps"], "short_traces", counts["short"],
              "early_timeout", counts["early"], "either", counts["either"])
    return int(problems)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    try:
        raise SystemExit(assess(parser.parse_args().csv))
    except (AssertionError, KeyError, ValueError, OSError, csv.Error) as exc:
        print(f"Invalid campaign: {exc!r}", file=sys.stderr)
        raise SystemExit(2) from exc
