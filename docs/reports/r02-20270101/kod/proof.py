#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check transition priorities and persistence of a denied association."""

import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]
old19 = runpy.run_path(str(REPORTS / "kod-20261230/proof.py"))
old20 = runpy.run_path(str(REPORTS / "kod-policy-20261230/proof.py"))
sat = old20["check"]


def transition(work, rtl, unit, probe, changes):
    work.mkdir(parents=True)
    sat.PROBES = {"client": probe}
    print(work.name, end=" ")
    sat.verify(work, rtl, "client", False)
    for name, before, after in changes:
        assert unit.count(before) == 1, before
        sat.MUTATIONS = {"client": (before, after)}
        print(name, end=" ")
        sat.verify(work, rtl, "client", True)


def prove(unit, work):
    work.mkdir(parents=True)
    (work / "client.sv").write_text(
        "`undef FORMAL\n" + unit + (HERE / "stop.svh").read_text()
    )
    (work / "test.sby").write_text("""[options]
mode prove
depth 3
timeout 100
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire client.sv
hierarchy -top arty_top_core_client
proc
delete -output arty_top_core_client/w:*
opt_clean -purge
prep -top arty_top_core_client
[files]
client.sv
""")
    with (work / "prove.log").open("w") as stream:
        subprocess.run(
            ["sby", "test.sby"],
            cwd=work,
            check=True,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    assert "successful proof by k-induction" in (work / "test/PASS").read_text()
    print(
        "stop PASS",
        (work / "test/model/design_smt2.smt2")
        .read_text()
        .count("; yosys-smt2-assert "),
        "assertions",
        flush=True,
    )


def main(top, work):
    if not __debug__:
        raise RuntimeError("enable assertions")
    rtl = top.read_text()
    (unit,) = re.findall(
        r"^module arty_top_core_client\(.*?(?=^endmodule$)",
        rtl,
        re.MULTILINE | re.DOTALL,
    )
    prove(unit, work / "stop")
    transition(
        work / "priority",
        rtl,
        unit,
        (HERE / "priority.svh").read_text(),
        [
            ("change", "rx_epoch == epoch", "rx_epoch[0] == epoch[0]"),
            ("late", "ready_t1) & (~late)", "ready_t1) & 1"),
            (
                "origin",
                "assign response_mode_ok = (oke | interleaved);",
                "assign response_mode_ok = 1;",
            ),
            ("priority", "(~rebasing)) & (~updating)", "(~rebasing)) & 1"),
            ("retain", "if ((~is_miss)) begin", "if (1) begin"),
            ("passive", "(~ignored_kod)", "1'b1"),
        ],
    )
    transition(
        work / "denial",
        rtl,
        unit,
        old19["CLIENT"],
        [
            (
                "membership",
                "server_slots <= server_slots_w;",
                "server_slots <= 4'b0001 << m_idx;",
            ),
            (
                "partial",
                "assign more_deny = (w_deny & (remaining != 4'h0));",
                "assign more_deny = 0;",
            ),
            (
                "late_stamp",
                "assign reset_anchor = ((tm_we | w_dis) ?",
                "assign reset_anchor = (w_dis ?",
            ),
        ],
    )
    gate = old20["gate_probe"](unit)
    assert gate != old20["GATE"]
    transition(work / "GATE", rtl, unit, gate, [])
    transition(
        work / "cadence",
        rtl,
        unit,
        (HERE / "cadence.svh").read_text(),
        [
            ("stale", "{{3{1'b0}}, exponent} >= ecur", "1'b1"),
            ("early", "(since[23:7] & ival_m)", "since[23:7]"),
        ],
    )
    transition(work / "COMMIT", rtl, unit, old20["COMMIT"], [])
    # Retain exactly the five original assertions. Splitting them avoids
    # a solver timeout on the compact build.
    for i, probe in enumerate(old20["refresh_parts"]()):
        transition(work / f"refresh{i}", rtl, unit, probe, [])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
