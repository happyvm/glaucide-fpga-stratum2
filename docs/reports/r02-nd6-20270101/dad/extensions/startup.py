#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a private X1 wrapper with the simulated MDIO and DAD startup."""

import csv
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MII = HERE.parent / "mii"
R02 = HERE.parents[2] / "r02-20270101"
X1 = R02 / "extensions/mii"
sys.path.insert(0, str(MII))
import run as dad


def generate():
    parent = (MII / "dad.sv").read_text()
    top = (X1 / "top.sv").read_text()
    pins = (R02 / "entrelacement/delayed/pins.svh").read_text()
    head, sep, body = parent.partition("  initial begin\n    if(!$value$plusargs")
    assert sep
    end = body[
        body.index("    @(negedge rx);\n    if (symbol!=0") : body.index(
            "  always @(posedge tx)"
        )
    ]
    start, sep, _ = top.partition('  `include "pins.svh"')
    assert sep
    stimulus = start[start.index("  initial begin\n    if (!$value$plusargs") :]
    top = head + stimulus + end[end.index("  initial begin #5000000;") :] + pins
    end_dad = end[: end.index("    $finish;")]
    boot = (
        """
    started=$time;
    for (stage=0; stage<4; stage=stage+1) begin
      @(negedge rx);
      $display("STEP %0d %0d %0d",stage,stamp(),active);
      if(stage==1) bring_up();
      if(stage>=2) advance_timeout();
      repeat (800) @(negedge rx);
    end
"""
        + end_dad
        + """
    if (active!=3 || conflict!=0) $fatal(1,"DAD failed");
    service=1;
"""
    )
    # Keep the original X1 phase and MII monitor. Deliver all pre-service
    # frames to the DAD checker with its own stage and virtual timestamps.
    edits = [
        ("module dad_tb;", "module calendar_tb;"),
        ("initial begin #7; forever #20 osc=!osc; end", "always #20 osc=!osc;"),
        ("  reg [7:0] feed[0:65535];", "  reg [4:0] feed[0:16383];"),
        (
            "integer stage=-1,words,margin,nib=0;",
            "integer stage=-1,words,margin=340; reg service=0;",
        ),
        ("    rst=0;", "    rst=0;" + boot),
        (
            '    if (dut.mii_tx.o_sfd) $display("SLOT',
            """    if (!service && dut.mii_tx.muted) $fatal(1,"muted startup");
    if (service && dut.mii_tx.o_sfd) $display("SLOT""",
        ),
        (
            '      $write("WIRE %0d ",sfd_pin);',
            """      if (service) $write("WIRE %0d ",sfd_pin);
      else $write("FRAME %0d %0d ",stage,sfd_pin-started+20*skipped);""",
        ),
    ]
    for old, new in edits:
        assert top.count(old) == 1, old
        top = top.replace(old, new)
    return top


def audit(work):
    expected = (X1 / "results.csv").read_bytes()
    assert (work / "results.csv").read_bytes() == expected
    plan = [
        dad.Step("boot", 0, "arp"),
        dad.Step("link", 0, "ns"),
        dad.Step("advance", 1, "ns"),
        dad.Step("advance", 2),
    ]
    summary = {}
    timings = {}
    with (work / "results.csv").open() as stream:
        for row in csv.DictReader(stream):
            path = work / row["profile"] / (row["ip"] + "-" + row["case"]) / "trace.log"
            lines = path.read_text().splitlines()
            (finish,) = [i for i, line in enumerate(lines) if line.startswith("END ")]
            result = dad.check(lines[: finish + 1], dad.Case("clear"), plan, 340)
            profile = row["profile"]
            assert result[6:10] == timings.setdefault(profile, result[6:10])
            assert not any(
                line.startswith(("FRAME ", "ACTIVE ", "ACK ", "FINISH "))
                for line in lines[finish + 1 :]
            )
            info = summary.setdefault(profile, Counter())
            info["starts"] += 1
            info["ns"] += sum(line.startswith("ACK ") for line in lines)
            info["requests"] += 1 + int(row["controls"])
            info["replies"] += int(bool(int(row["reply_bytes"]))) + int(row["controls"])
            info["controls"] += int(row["controls"])
    assert len(summary) == 3 and all(
        c["starts"] == 40 and c["ns"] == 80 for c in summary.values()
    )
    with (work / "startup.csv").open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        keys = ("starts", "ns", "requests", "replies", "controls")
        writer.writerow(
            ("profile", *keys, "ns_ll_ns", "ns_gua_ns", "ready_ll_ns", "ready_gua_ns")
        )
        for profile, info in summary.items():
            writer.writerow((profile, *(info[k] for k in keys), *timings[profile]))
    print("120 DAD sequences verified, X1 CSV identical")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("python3 -B startup.py build|audit WORK")
    work = Path(sys.argv[2])
    if sys.argv[1] == "build":
        (work / "top.sv").write_text(generate())
    elif sys.argv[1] == "audit":
        audit(work)
    else:
        raise SystemExit("Unknown step")
