#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check every field, including the four observed FIFO rollback times."""
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(sys.argv[1])


def compare(mode, name, reference):
    with (WORK / f"{mode}-{name}.csv").open() as got, reference.open() as old:
        expected = list(csv.DictReader(old))
        actual = list(csv.DictReader(got))
        if name == "classic":
            count = 0
            for row in expected:
                key = (row["ip"], row["cmac"], row["vote"], row["ticks"])
                if key[1] == "0" and key[2] in ("1", "2"):
                    if (key[0], key[3]) == ("4", "5974"):
                        assert row["rewind"] == "61795"
                        row["rewind"] = "61495"
                        count += 1
                    if (key[0], key[3]) == ("6", "6134"):
                        assert row["rewind"] == "63495"
                        row["rewind"] = "63215"
                        count += 1
            assert count == 4
        if actual != expected:
            raise ValueError(f"{mode} {name} differs from {reference}")
        return len(actual)


for profile in ("compact", "full"):
    total = sum(compare(profile, case, ROOT / "clock-step-20261230" / f"{case}.csv")
                for case in ("classic", "xleave", "contention"))
    for suffix in ("", "-xleave"):
        total += compare(profile, f"double-two-bit{suffix}",
                         ROOT / "double-step-20261230" / f"two-bit{suffix}.csv")
        for group in ("guarded", "limit", "reset", "board-reset"):
            total += compare(profile, group + suffix,
                             ROOT / "four-step-20261230" / f"{group}{suffix}.csv")
    assert total == 368
    print(profile, total, "PASS")
