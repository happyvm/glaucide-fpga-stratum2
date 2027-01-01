#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound the gap from any accepted return to a subsequent SFD in TX edges."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path[:0] = [
    str(BASE / name)
    for name in ("store-20261231", "p02-mac-20261231", "p02-retire-20261231")
]
import delivery
import feedback
from store import once, run
from verify import compare


def main(compact, sfd, work):
    # The observer has no feedback to the TX store. Fail on any other
    # difference before proving the shared logic on the compact build.
    compare(compact, sfd)
    feedback.main(compact, work / "feedback")
    rtl = (work / "feedback/prove/store.sv").read_text()
    spec = (BASE / "s01-service-20270101/spacing.svh").read_text()
    spec = once(
        spec,
        "    cover (!rst && previous && f_w && send);",
        """
    // age counts preceding TX edges, excluding a coincident SYS handoff.
    // The current TX edge accepting the SFD is the fourth at the earliest.
    if (!rst && f_r && take_sfd) begin
        assert (!(f_w && send));
        assert (age >= 3);
    end
    cover (!rst && previous && f_r && take_sfd && age == 3);
    cover (!rst && previous && f_w && send);""",
    )
    full = once(rtl, "endmodule", spec)
    run(work / "gap", full, depth=2)
    run(work / "witness", full, "cover", 55, covers=7)
    run(
        work / "longer",
        once(full, "assert (age >= 3);", "assert (age >= 4);"),
        "bmc",
        55,
        True,
    )
    delivery.main(compact, sfd, work / "return")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
