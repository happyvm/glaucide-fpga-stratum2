#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound a request across successive drain windows of the generated router."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "tx-admission-20261230/proof"
sys.path.insert(0, str(BASE))
from run import extract, test


def main(compact, sfd, work):
    rtl = extract(sfd)
    if rtl != extract(compact) or not __debug__:
        raise ValueError("check profiles or optimization")
    rtl = (
        rtl.removesuffix("endmodule\n")
        + (BASE / "route.svh").read_text()
        + (HERE / "window.svh").read_text()
        + "\nendmodule\n"
    )
    for limit in ("4", "5"):
        model = rtl.replace("@MAX@", limit)
        folder = work / limit
        for task in ("prove", "cover"):
            test(model, folder, task)
        tb = (
            (BASE / "rounds.sv")
            .read_text()
            .split("  integer n,i,count,interval,k,words;")[0]
        )
        tb += (HERE / "deadline.svh").read_text().replace("@MAX@", limit)
        (folder / "tb.sv").write_text(extract(sfd) + tb)
        subprocess.run(
            ["iverilog", "-g2012", "-s", "rounds", "-o", "sim", "tb.sv"],
            cwd=folder,
            check=True,
        )
        subprocess.run(["vvp", "sim"], cwd=folder, check=True)
    for name, old, new in [
        ("withdraw", "watching <= eligible &&", "watching <= "),
        ("age", "elapsed_net + 1'b1", "elapsed_net + 2'd2"),
    ]:
        if rtl.count(old) != 1:
            raise ValueError(old)
        test(model.replace(old, new), work / name, "bmc", "FAIL")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
