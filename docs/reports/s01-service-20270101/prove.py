#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reuse the actual feedback cone and its clock-enable product."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
import feedback
from store import once, run


def main(top, sfd, work):
    sys.path.insert(0, str(HERE.parent / "p02-mac-20261231"))
    from verify import compare

    compare(top, sfd)
    feedback.main(top, work / "feedback")
    rtl = (work / "feedback/prove/store.sv").read_text()
    rtl = once(rtl, "endmodule", (HERE / "spacing.svh").read_text())
    run(work / "spacing", rtl, depth=2)
    run(work / "witness", rtl, "cover", 55, covers=6)
    run(work / "extra", once(rtl, "5'd4 + win", "5'd5 + win"), "bmc", 55, True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
