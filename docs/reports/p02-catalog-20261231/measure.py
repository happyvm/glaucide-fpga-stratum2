#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the measurement stage of the generated client with independent timestamps."""

import subprocess
import sys
from pathlib import Path

from focused import HERE, extract
from store import once


def measure(source, work):
    unit, rtl = extract(source, "client")
    work.mkdir(parents=True)
    rtl = "`undef FORMAL\n" + once(
        rtl, "endmodule", (HERE / "arithmetic.svh").read_text() + "\nendmodule"
    )
    (work / "measure.sv").write_text(rtl)
    (work / "measure.sby").write_text(f"""[tasks]
prove
cover
[options]
prove: mode prove
cover: mode cover
prove: depth 4
cover: depth 6
timeout 180
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire measure.sv
hierarchy -top {unit}
proc
delete -output w:*
cutpoint w:measure_t1 w:measure_t2 w:measure_t4 w:t3 w:st w:wait_tx
opt_clean -purge
prep -top {unit}
check -assert
[files]
measure.sv
""")
    subprocess.run(["sby", "--prefix", "stages", "measure.sby"], cwd=work, check=True)
    for task in ("prove", "cover"):
        result = (work / ("stages_" + task) / "PASS").read_text()
        if task == "cover" and result.count("reached cover statement") != 6:
            raise ValueError(result)


if __name__ == "__main__":
    source, work = map(Path, sys.argv[1:])
    measure(source.read_text(), work)
