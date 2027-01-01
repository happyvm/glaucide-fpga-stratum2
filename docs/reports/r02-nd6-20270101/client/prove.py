#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Control ledger of the IPv6 client in the generated NET domain."""
import hashlib
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
driver = runpy.run_path(str(HERE.parents[1] / "p02-top-20261231/check.py"))
UNIT = "arty_top_core_client"
run = driver["run"]


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def cover(work, model, count):
    # Mapping the four-row memories keeps the guided traces cheap for Z3.
    work.mkdir(parents=True)
    (work / "model.sv").write_text("`undef FORMAL\n" + model)
    (work / "check.sby").write_text("""[options]
mode cover
depth 78
timeout 240

[engines]
smtbmc z3

[script]
read_verilog -formal -sv -noautowire model.sv
hierarchy -check -top f_trial
proc
flatten
prep -top f_trial
memory_map
opt
select -assert-none t:$assume r:FLAVOR=assume

[files]
model.sv
""")
    with (work / "run.log").open("w") as log:
        subprocess.run(["sby", "check.sby"], cwd=work, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    steps = re.findall(r"Reached cover statement in step (\d+)", (work / "run.log").read_text())
    if (work / "check/status").read_text().split()[0] != "PASS" or len(steps) != count:
        raise ValueError(work / "run.log")
    print(work.name, "cover PASS", count, "reached, steps", ",".join(steps), flush=True)


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[3] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    checks = (HERE / "check.svh").read_text()
    for profile, path in (("compact", compact), ("sfd", sfd)):
        raw = driver["extract"](path.read_text(), UNIT)
        model = raw.removesuffix("endmodule\n") + checks
        print(profile, digest(raw), "monitor", digest(model), flush=True)
        run(work / profile, model, UNIT, depth=3, count=checks.count("assert ("))

    cases = {
        "group": (0, 0, 2, [
            "nd_waiters == 3 && nd_active == 3",
            "nd_unreachable == 3 && !nd_failed",
            "!nd_unreachable && nd_failed == 3",
            "f_drop && !f_sent && nd_failed != 3",
        ]),
        "step": (1, 0, 2, [
            "nd_stale && nd_active == 3 && !nd_waiters",
            "nd_settle == 3 && !nd_active && !f_old",
        ]),
        "disable": (0, 1, 2, ["nd_unreachable == 1 && !up1_en"]),
        "success": (0, 0, 1, [
            "nd_waiters == 3 && nd_result == 1",
            "nd_settle == 3 && !nd_waiters && !f_old",
        ]),
    }
    # The diagnostic client adds an output only. Each induction ran
    # independently above. The witnesses below use the compact client.
    raw = driver["extract"](compact.read_text(), UNIT)
    model = raw.removesuffix("endmodule\n") + checks.removesuffix("endmodule\n")
    for name, (step, disable, result, covers) in cases.items():
        pins = driver["inputs"](raw)
        pins.update(
            clk_net="clk_net", up0_en="1'b1", up1_en=f"!({disable} && f_t >= 48)",
            up0_v6="1'b1", up1_v6="1'b1", up0_addr="128'h20010db8000000000000000000000011",
            up1_addr="128'h20010db8000000000000000000000022",
            gateway6="128'hfe800000000000000000000000000001",
            poll_log2="8'd6", time_rw="{6'd0, f_tick, 42'd0, f_epoch}",
            nd_lookup_ready="1'b1", nd_rsp_valid="1'b1", nd_resolve_ready="1'b1",
            nd_result=f"(f_t == 54 ? 2'd{result} : 2'd0)",
        )
        guide = (HERE / "guide.svh").read_text().replace("@STEP@", str(step)).replace(
            "@PINS@", ",\n    ".join(f".{key}({value})" for key, value in pins.items()))
        job = (model + "always @(posedge clk_net) begin\n" +
               "".join(f"  cover ({item});\n" for item in covers) +
               "end\nendmodule\n" + guide)
        cover(work / name, job, len(covers))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
