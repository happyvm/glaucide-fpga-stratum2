#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a local two-slot configuration and a return-strobe fault injector."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def build(top, dest):
    dest.mkdir(parents=True)
    sv = (REPORTS / "s01-top-20270101/top.sv").read_text()
    before, after = sv.split("  // Optional single timer")
    start = '  initial begin\n    if (!$value$plusargs("words='
    monitor = (
        (REPORTS / "s01-turn-20270101/monitor.svh")
        .read_text()
        .split("  reg active_rx")[1]
    )
    monitor = "  reg active_rx" + monitor.split("  final if")[0]
    sv = (
        before
        + (HERE / "stim.svh").read_text()
        + start
        + after.split(start)[1].split("endmodule")[0]
        + monitor
        + '  final if (nib!=0) $fatal(1,"unfinished");\nendmodule\n'
    )
    (dest / "top.sv").write_text(sv)
    rtl = top.read_text()
    for i in [1, 2, 3]:
        rtl = once(
            rtl,
            f"assign up{i}_en = 1;",
            f"assign up{i}_en = " + ("route_top_tb.pair;" if i == 1 else "0;"),
        )
    addr = next(line for line in rtl.splitlines() if "assign up1_addr = " in line)
    rtl = once(rtl, addr, "  assign up1_addr = up0_addr;")
    rtl = once(
        rtl,
        ".stamp_present(client_present),",
        ".stamp_present(client_present & ~route_top_tb.mute),",
    )
    (dest / "test.v").write_text(rtl)
    blocks = ["load", "sfd", "peers", "samples", "uart"]
    hdl = REPORTS.parents[1] / "rtl/hdl"
    with (dest / "build.log").open("w") as stream:
        subprocess.run(
            [
                "verilator",
                "--binary",
                "--timing",
                "-j",
                "4",
                "-Wno-fatal",
                "--top-module",
                "route_top_tb",
                "--Mdir",
                "obj",
                "top.sv",
                "test.v",
                *[hdl / f"arty_debug_{x}.v" for x in blocks],
            ],
            cwd=dest,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
        )


if __name__ == "__main__":
    build(*[Path(p).resolve() for p in sys.argv[1:]])
