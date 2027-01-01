#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare Rust traces to Verilog for the local IPv4 delivery criteria."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from tools.cosim import replay

CASES = {
    "ipv4_native32": {
        "rx_local_delivery_uses_configured_prefix_and_preserves_low_ttl",
        "rx_table",
        "rx_truncated_and_err",
        "rfc1071_ipv4_checksum_includes_every_option_word_under_stalls",
    },
    "ping4": {"negative_vectors_ipv4"},
    "udp4_tx_native32": {"chain_negative_vectors"},
    "top": {"ntp_vectors_end_to_end", "negative_vectors_end_to_end"},
    "security_amplification": {"subnet_broadcast_source_is_silent_and_remote_unicast_still_works"},
    "top_split32": {
        "ipv4_client_delivers_ttl_zero_and_one_except_from_local_directed_broadcast",
        "split_clock_preserves_distinct_off_subnet_ipv4_load_clients",
    },
}


def main(work):
    replay.CACHE_DIR = work / "cache"
    cases = [c for c in replay.inventory(work / "benches.jsonl")
             if c[1] in CASES.get(c[0], ())]
    assert {(c[0], c[1]) for c in cases} == {
        (suite, name) for suite, names in CASES.items() for name in names
    }
    assert len(cases) == sum(map(len, CASES.values()))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("suite", "test", "result", "benches"))

    def run(case):
        return replay.run_case(case, work / "cosim", "fst2tb", 600, False)

    with ThreadPoolExecutor(3) as pool:
        for row in pool.map(run, cases):
            writer.writerow(row[:4])
            sys.stdout.flush()
            assert row[2] == "PASS" and row[3] > 0, row


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(Path(sys.argv[1]).resolve())
