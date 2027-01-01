#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay local DAD, normal ND, echo and PHY simulation vectors against generated HDL."""

import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.cosim import replay


def main(work):
    replay.CACHE_DIR = work / "cache"
    additional = {
        "link_goes_up_and_down_through_the_latched_status",
        "ready_never_without_id_ok",
        "ns_back_to_back_gaps_backpressure",
        "echo_ignored_cases",
        "ns_literals_from_python_model",
        "ns_source_selection",
        "na_during_resolution_sets_stale_and_router_once",
        "na_without_matching_resolution_is_not_learned",
        "resolve_of_own_address_is_dropped",
        "neighbours_sharing_multicast_group_keep_distinct_pending_targets_and_cache_entries",
    }
    tests = sorted(
        c
        for c in replay.inventory(work / "benches.jsonl")
        if c[0] == "control32" or c[1].split("::")[-1] in additional
    )
    assert len(tests) == 21 and sum("dad_" in t[1] for t in tests) == 4, tests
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
