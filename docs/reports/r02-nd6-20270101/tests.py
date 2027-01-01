#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all Cargo suites, RFC subset and the eight new ND6 cases."""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
read = runpy.run_path(str(HERE.parent / "r02-20270101/tests.py"))["read"]

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    full, suites = read(Path(sys.argv[1]), 59, 1105, False)
    rfc, selected = read(Path(sys.argv[2]), 12, 309, True)
    assert rfc <= full
    assert ("tests/top_split32.rs", "cold_france_recovers_quickly_when_the_phy_needs_seven_seconds") in full
    assert any(test == "trim_500_ppm_over_one_second" for _, test in full)
    for suite, count in (("tests/control32.rs", 3), ("tests/ntp_client.rs", 5)):
        assert sum(name == suite and case.startswith("nd_") for name, case in full) == count
    print("suite,passed,rfc_passed")
    for name, n in sorted(suites.items()):
        print(f"{name},{n},{selected.get(name, 0)}")
    print(f"Total,{len(full)},{len(rfc)}")
