#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-check Cargo's full run and its RFC subset, without machine-specific paths."""

import re
import sys
from pathlib import Path


def read(path, suites, count, filtered):
    data = path.read_text()
    assert not re.search(r"^error|FAILED|^thread .*panicked", data, re.MULTILINE), path
    names = re.findall(
        r"^ +(?:Running (?:unittests )?|Doc-tests )(\S+)", data, re.MULTILINE
    )
    chunks = re.split(r"^ +(?:Running |Doc-tests )", data, flags=re.MULTILINE)[1:]
    assert len(set(names)) == len(chunks) == suites, names
    cases = set()
    by_suite = {}
    for name, log in zip(names, chunks, strict=True):
        ((n, ignored),) = re.findall(
            r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;",
            log,
            re.MULTILINE,
        )
        assert filtered or int(ignored) == 0, name
        ran = re.findall(
            r"^test (\S+)(?: - should panic)? \.\.\. ok$", log, re.MULTILINE
        )
        assert len(set(ran)) == len(ran) == int(n), name
        cases.update((name, test) for test in ran)
        by_suite[name] = len(ran)
    assert len(cases) == count, len(cases)
    return cases, by_suite


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    full, all_tests = read(Path(sys.argv[1]), 60, 1152, False)
    rfc, selected = read(Path(sys.argv[2]), 12, 314, True)
    assert rfc <= full
    assert any(test == "trim_500_ppm_over_one_second" for _, test in full)
    assert (
        "tests/top_split32.rs",
        "cold_france_recovers_quickly_when_the_phy_needs_seven_seconds",
    ) in full
    assert {
        ("tests/ipv4_native32.rs", "rx_local_delivery_uses_configured_prefix_and_preserves_low_ttl"),
        ("tests/top_split32.rs", "ipv4_client_delivers_ttl_zero_and_one_except_from_local_directed_broadcast"),
        ("tests/security_amplification.rs", "subnet_broadcast_source_is_silent_and_remote_unicast_still_works"),
        ("src/bin/top_gen.rs", "france_image_date_is_reproducible_across_ntp_eras"),
        ("tests/client_sync.rs", "cold_start_holds_stratum_16_until_the_image_date_then_recovers"),
        ("tests/servo.rs", "cold_start_compares_the_corrected_date_modulo_one_ntp_era"),
        ("tests/servo.rs", "cold_start_rejects_small_errors_too_and_can_then_synchronise"),
        ("tests/top_split32.rs", "icmp4_option_problem_points_to_the_first_bad_octet"),
        ("tests/top_split32.rs", "icmp4_port_unreachable_quotes_options_and_udp_header"),
        ("tests/top_split32.rs", "icmp4_protocol_unreachable_preserves_echo"),
        ("tests/top_split32.rs", "icmp4_rejects_invalid_frames_then_limits_errors_without_blocking_ntp"),
    } <= full
    print("suite,passed,rfc_passed")
    for name, n in sorted(all_tests.items()):
        print(f"{name},{n},{selected.get(name, 0)}")
    print(f"Total,{len(full)},{len(rfc)}")
