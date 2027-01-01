#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the ICMPv4 NET monitor on a private copy of each generated module."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import os
import re
import subprocess
import xml.etree.ElementTree as ET

TOP = "arty_top_core_unreachable4"
HERE = Path(__file__).resolve().parent


def run(work, module, task, depth, failure=None):
    work.mkdir(parents=True)
    monitor = (HERE / "monitor.svh").read_text()
    # Keep only this monitor's checks. No change to logic or initial values.
    model = (
        "`undef FORMAL\n"
        + module.removesuffix("endmodule\n")
        + monitor
        + "endmodule\n"
    )
    (work / "model.sv").write_text(model)
    (work / "check.sby").write_text(f"""[options]
mode {task}
depth {depth}
timeout 60

[engines]
smtbmc z3

[script]
read_verilog -formal -sv -noautowire model.sv
prep -top {TOP}
select -assert-none t:$assume r:FLAVOR=assume

[files]
model.sv
""")
    with (work / "log").open("w") as log:
        process = subprocess.run(
            ["sby", "check.sby"], cwd=work, stdout=log, stderr=subprocess.STDOUT
        )
    log = (work / "log").read_text()
    if not (work / "check/status").exists():
        raise RuntimeError(work / "log")
    status = (work / "check/status").read_text().split()[0]
    if (status, process.returncode) != (("FAIL", 2) if failure else ("PASS", 0)):
        raise RuntimeError(work / "log")
    xml = ET.parse(work / "check/check.xml")
    if xml.findall('.//testcase[@type="ASSUME"]'):
        raise RuntimeError("unexpected assumption")
    if task == "prove":
        count = monitor.count("assert (")
        checks = xml.findall('.//testcase[@type="ASSERT"]')
        if len(checks) != count or "successful proof by k-induction." not in log:
            raise RuntimeError(work / "check/check.xml")
        print(work.name, "induction PASS", count, "assertions", flush=True)
    elif task == "cover":
        steps = re.findall(r"Reached cover statement in step (\d+)", log)
        if len(steps) != monitor.count("cover ("):
            raise RuntimeError(work / "log")
        print(work.name, "cover PASS steps", ",".join(steps), flush=True)
    elif failure:
        (line,) = [n for n, s in enumerate(model.splitlines(), 1) if failure in s]
        (step,) = re.findall(
            rf"failed assertion .*? at model.sv:{line}\.[^\n]+ step (\d+)", log
        )
        print(work.name, "expected counterexample at step", step, flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("tops", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    modules = []
    for label, path in (("compact", "rtl"), ("plain", "plain"), ("sfd", "synth/rtl")):
        source = (args.tops / path / "arty_top.v").read_text()
        (module,) = re.findall(rf"^module {TOP}\(\n.*?^endmodule\n", source, re.M | re.S)
        modules.append(module)
        print(label, "sha256", sha256(module.encode()).hexdigest(), flush=True)
        run(args.work / (label + "-prove"), module, "prove", 3)
        run(args.work / (label + "-cover"), module, "cover", 16)

    # Change only a private copy and require failure at the intended assertion.
    if len(set(modules)) != 1:
        raise RuntimeError("recheck the negative controls for distinct implementations")
    module = modules[0]
    for name, old, new, clause in (
        (
            "early",
            f"cooldown <= 23'b{4_999_999:b};",
            "cooldown <= 23'd4999998;",
            "assert (cooldown == F_RELOAD);",
        ),
        (
            "stall",
            "assign send = (sending & icmp_data_ready);",
            "assign send = sending;",
            "assert (!sending || (icmp_data_valid == icmp_data_ready && !icmp_meta_valid));",
        ),
    ):
        if module.count(old) != 1:
            raise RuntimeError("mutation site missing or ambiguous: " + name)
        run(args.work / name, module.replace(old, new), "bmc", 8, clause)


if __name__ == "__main__":
    main()
