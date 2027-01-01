#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare Rust traces to Verilog for cold acquisition and IPv4 errors."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from tools.cosim import replay

SHARED = {
    "rfc1122_s3_2_1_8_ipv4_option_chain_checks_length_padding_and_checksum",
    "rfc791_s3_1_only_ipv4_udp_protocol_dispatches_ntp",
}
CASES = {
    "servo": {
        "cold_start_compares_the_corrected_date_modulo_one_ntp_era",
        "cold_start_rejects_small_errors_too_and_can_then_synchronise",
        "rfc5905_s11_3_panic_threshold_after_lock_is_strict_for_both_signs",
    },
    "client_sync": {"cold_start_holds_stratum_16_until_the_image_date_then_recovers"},
    "top_native32": SHARED,
    "top_split32": SHARED | {
        "cold_france_four_sources_sync_the_mixed_server",
        "cold_france_never_steps_on_two_sources_alone",
        "icmp4_port_unreachable_quotes_options_and_udp_header",
        "icmp4_option_problem_points_to_the_first_bad_octet",
        "icmp4_protocol_unreachable_preserves_echo",
        "icmp4_rejects_invalid_frames_then_limits_errors_without_blocking_ntp",
        "rfc5905_s9_1_empty_payload_and_wrong_destination_port_cannot_close_a_poll",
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
