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
    full, all_tests = read(Path(sys.argv[1]), 59, 1097, False)
    rfc, selected = read(Path(sys.argv[2]), 12, 309, True)
    assert rfc <= full
    assert any(test == "trim_500_ppm_over_one_second" for _, test in full)
    assert (
        "tests/top_split32.rs",
        "cold_france_recovers_quickly_when_the_phy_needs_seven_seconds",
    ) in full
    print("suite,passed,rfc_passed")
    for name, n in sorted(all_tests.items()):
        print(f"{name},{n},{selected.get(name, 0)}")
    print(f"Total,{len(full)},{len(rfc)}")
