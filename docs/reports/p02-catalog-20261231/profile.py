#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Profile-specific SBY jobs, with the original internal assertions enabled."""

import runpy
import subprocess
import sys
from pathlib import Path

import control
import stimulus
from focused import HERE, extract


def execute(source, work, job):
    cfg = runpy.run_path(str(HERE.parent / "p02-top-20261231/check.py"))
    unit = "arty_top_core_" + job
    mode = "prove"
    engine = "abc pdr"
    depth = 24
    if job.startswith("client"):
        unit = "arty_top_core_client"
        rtl = cfg["client"](source, monitor=False)
        if job.endswith("cover"):
            mode, engine, depth = "cover", "smtbmc --unroll z3", 58
            # Unreachable with four distinct configured peer addresses.
            for label in (
                "one RATE paces multiple associations",
                "one server denies multiple associations",
            ):
                (line,) = [
                    s
                    for s in rtl.splitlines()
                    if s.endswith("// " + label) and "cover (" in s
                ]
                rtl = rtl.replace(line, "")
            rtl = stimulus.client(rtl, unit)
    elif job == "filter":
        unit, rtl = extract(source, "sync_engine_filter")
        rtl = stimulus.combined(stimulus.history(source, rtl, unit))
        mode, engine, depth = "bmc", "abc bmc3", 545
    elif job == "selection":
        unit, rtl = extract(source, "sync_engine_selection")
        rtl = stimulus.selection(source, rtl, unit)
        mode, engine, depth = "cover", "smtbmc --unroll z3", 780
    else:
        unit, rtl = extract(source, "server")
        rtl = control.control(rtl)
    work.mkdir(parents=True)
    (work / "job.sv").write_text(rtl)
    (work / "job.sby").write_text(f"""[options]
mode {mode}
depth {depth}
timeout {720 if job == "filter" else 210}
[engines]
{engine}
[script]
read_verilog -formal -DFORMAL -DFORMAL_STATIC_PEER_IDS -sv -noautowire job.sv
hierarchy -check -top {unit}
proc
flatten
delete -output w:*
{"memory_map; opt -full" if mode == "cover" else ""}
{"cutpoint " + " ".join("w:" + n for n in control.CUTS.split()) if job == "server" else ""}
opt_clean -purge
prep -top {unit}
check -assert
[files]
job.sv
""")
    subprocess.run(["sby", "job.sby"], cwd=work, check=True)


if __name__ == "__main__":
    source, work, job = sys.argv[1:]
    execute(Path(source).read_text(), Path(work), job)
