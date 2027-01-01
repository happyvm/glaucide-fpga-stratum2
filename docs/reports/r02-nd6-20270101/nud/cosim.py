#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay ND, route decisions and startup against the generated modules."""

import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.cosim import replay


def main(work):
    replay.CACHE_DIR = work / "cache"

    def selected(suite, test):
        if suite == "nd_client":
            return test != "lowers_to_verilog"
        if suite == "ntp_client":
            return any(
                term in test
                for term in ("resolution", "neighbor_", "next_hop_ipv6", "routed_poll")
            )
        if suite == "top_split32":
            return test.startswith(("rfc4861_", "rfc6724_"))
        if suite == "control32":
            return test.startswith(("nd_", "dad_"))
        return False

    tests = sorted(
        c for c in replay.inventory(work / "benches.jsonl") if selected(*c[:2])
    )
    assert len(tests) == 64 and sum("refresh_" in t[1] for t in tests) == 6, tests
    assert sum(t[0] == "nd_client" and t[1].startswith("nud_") for t in tests) == 7
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("suite", "test", "result", "benches"))

    def run(case):
        return replay.run_case(case, work / "cosim", "fst2tb", 600, False)

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(run, tests))
    writer.writerows(row[:4] for row in rows)
    assert all(row[2] == "PASS" and row[3] > 0 for row in rows)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(Path(sys.argv[1]).resolve())
