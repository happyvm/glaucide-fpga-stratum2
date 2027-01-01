#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the remaining Ethernet suffix cannot wait on a later payload."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = runpy.run_path(str(HERE.parent / "s01-source-20270101/prove.py"))


def main(compact, sfd, work):
    rtl = src["ethernet"](compact)
    assert rtl == src["ethernet"](sfd)
    rtl = rtl.rsplit("endmodule", 1)[0] + (HERE / "tail.svh").read_text()
    run = src["run"]
    run(work / "tail", rtl, depth=7, unit="drain")
    assert "successful proof by k-induction" in (work / "tail/test/PASS").read_text()
    marker = rtl.rindex("// SPDX-License-Identifier:")
    bench = (
        re.sub(r"^\s*cover \(.*?;", "", rtl[:marker], flags=re.MULTILINE) + rtl[marker:]
    )
    run(work / "cover", bench, "cover", 16, covers=1, unit="drain")
    run(
        work / "bad",
        src["once"](bench, "assert (debt<=1);", "assert (debt==0);"),
        "bmc",
        14,
        True,
        unit="drain",
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
