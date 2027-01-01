#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the real router and the ARP word producer of the two top profiles."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "tx-admission-20261230/proof"
route = runpy.run_path(str(BASE / "run.py"))
store = runpy.run_path(str(HERE.parent / "store-20261231/store.py"))
once = store["once"]
UNIT = "arty_top_core_arp"


def modules(top):
    rtl = top.read_text()
    (arp,) = re.findall(
        r"^module " + UNIT + r"\(.*?(?=^endmodule$)", rtl, re.MULTILINE | re.DOTALL
    )
    (inst,) = re.findall(
        r"^  " + UNIT + r" arp\(.*?^  \);", rtl, re.MULTILINE | re.DOTALL
    )
    for port, bus in [("hdr", "h0"), ("out_payload", "p0")]:
        for suffix in ("data", "ready", "valid"):
            if f".{port}_{suffix}({bus}_tx_{suffix})" not in inst:
                raise ValueError(port)
    return arp, route["extract"](top)


def main(compact, sfd, work):
    arp, unit = modules(sfd)
    if (arp, unit) != modules(compact) or not __debug__:
        raise ValueError("profiles or Python assertions")
    router = (
        unit.removesuffix("endmodule\n")
        + (BASE / "route.svh").read_text()
        + (HERE / "recurrence.svh").read_text()
        + "\nendmodule\n"
    )
    for mode in ("prove", "cover"):
        route["test"](router, work / "route", mode)
    route["test"](
        once(router, "(!competing && !finished)", "(!competing)"),
        work / "missing_finish",
        "bmc",
        "FAIL",
    )
    arp = "`undef FORMAL\n" + arp + (HERE / "arp.svh").read_text()
    run = store["run"]
    run(work / "arp", arp, depth=2, unit=UNIT)
    run(work / "arp_end", arp, "cover", 16, covers=1, unit=UNIT)
    run(
        work / "arp_short",
        once(
            arp,
            "assign t_last = (tx_cnt == 5'h6);",
            "assign t_last = (tx_cnt == 5'h5);",
        ),
        "bmc",
        16,
        True,
        unit=UNIT,
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
