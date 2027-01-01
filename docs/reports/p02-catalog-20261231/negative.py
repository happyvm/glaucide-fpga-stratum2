#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A run without demobilisation must fail the joint filter witness."""

import subprocess
import sys
from pathlib import Path

from focused import once


def negative(work):
    folder = work / "no_withdraw"
    folder.mkdir()
    original = work / "filter"
    rtl = once(
        (original / "job.sv").read_text(),
        "assign miss_data = {event_n >= 4,18'd0};",
        "assign miss_data = 19'd0;",
    )
    (folder / "job.sv").write_text(rtl)
    config = once(
        (original / "job.sby").read_text(), "mode bmc", "mode bmc\naigsmt none"
    )
    (folder / "job.sby").write_text(config)
    result = subprocess.run(["sby", "job.sby"], cwd=folder, check=False)
    if result.returncode != 2 or not (folder / "job/FAIL").exists():
        raise ValueError("missing negative control")


if __name__ == "__main__":
    negative(Path(sys.argv[1]))
