#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the new placement with the unchanged local qualification checks."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(work):
    base = work / "floor39"
    reports = HERE / "floor39"
    verify = runpy.run_path(str(HERE.parent / "qualification-20261231/timing.py"))
    verify["main"](
        base / "route",
        base / "paths",
        base / "gray",
        reference=reports / "gray.tsv",
        sync_reference=reports / "sync.tsv",
    )
    assert set(
        re.findall(
            r"Total control sets\s*\|\s*(\d+)", (base / "controls.rpt").read_text()
        )
    ) == {"835"}
    assert (base / "signoff.txt").read_text().endswith("PASS\n")
    assert (work / "released/release.csv").read_bytes() == (
        reports / "release.csv"
    ).read_bytes()
    assert (work / "resets/resets.csv").read_bytes() == (
        reports / "resets.csv"
    ).read_bytes()
    print("PASS 835 control sets, release, resets")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
