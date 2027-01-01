#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check split NET properties without modifying a generated or routed design."""

import argparse
import hashlib
import os
import re
import runpy
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
TX = HERE.parent / "tx-admission-20261230"
credits = runpy.run_path(str(TX / "credits/run.py"))
extract, only = credits["extract"], credits["only"]
CORE = "arty_top_core"


def instance(parent, name):
    return only(rf"^  {CORE}_{name} {name}\(\n.*?^  \);", parent)


def client(source, monitor=True):
    core = extract(source, CORE)
    cfg = extract(source, CORE + "_cfg")
    module = extract(source, CORE + "_client")
    links = [f"up{i}_{k}" for i in range(4) for k in ("addr", "en", "v6")] + [
        "poll_log2"
    ]
    for name in ["cfg", "client"]:
        for link in links + ["clk_net", "rst_net"]:
            if only(rf"\.{link}\((\w+)\)", instance(core, name)) != link:
                raise ValueError(f"{name}.{link}")
    # Instantiate the original configuration module on the original peer inputs.
    wires = []
    for link in links:
        decl = only(rf"^  input (?:\[\d+:0\] )?{link},\n", module)
        module = module.replace(decl, "")
        wires.append(decl.replace("input", "wire").replace(",", ";"))
    ports = ", ".join(f".{s}({s})" for s in links + ["clk_net", "rst_net", "rst"])
    module = module.replace(
        "\n);", "\n);\n" + "".join(wires) + f"{CORE}_cfg cfg({ports});", 1
    )
    if monitor:
        module = (
            module.removesuffix("endmodule\n")
            + (HERE / "client.svh").read_text()
            + "endmodule\n"
        )
    return cfg + module


def run(out, text, top, depth=2, task="prove", count=None, failure=None):
    out.mkdir(parents=True)
    (out / "model.sv").write_text("`undef FORMAL\n" + text)
    (out / "check.sby").write_text(f"""[options]
mode {task}
depth {depth}
timeout 240

[engines]
smtbmc z3

[script]
read_verilog -formal -sv -noautowire model.sv
hierarchy -check -top {top}
proc
flatten
prep -top {top}
select -assert-none t:$assume r:FLAVOR=assume

[files]
model.sv
""")
    with (out / "run.log").open("w") as stream:
        result = subprocess.run(
            ["sby", "check.sby"],
            cwd=out,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
        )
    verdict = (out / "check/status").read_text().split()[0]
    log = (out / "run.log").read_text()
    expect = "FAIL" if failure else "PASS"
    if verdict != expect or result.returncode != {"PASS": 0, "FAIL": 2}[expect]:
        raise ValueError(out / "run.log")
    xml = ET.parse(out / "check/check.xml")
    if xml.findall('.//testcase[@type="ASSUME"]'):
        raise ValueError("unexpected assumption")
    if task == "prove":
        checks = xml.findall('.//testcase[@type="ASSERT"]')
        if len(checks) != count or "successful proof by k-induction." not in log:
            raise ValueError(out / "check/check.xml")
        detail = f"{len(checks)} assertions"
    elif task == "cover":
        steps = re.findall(r"Reached cover statement in step (\d+)", log)
        if len(steps) != count:
            raise ValueError(out / "run.log")
        detail = f"{len(steps)} reached, steps " + ",".join(steps)
    else:
        (line,) = [
            i
            for i, s in enumerate(("`undef FORMAL\n" + text).splitlines(), 1)
            if failure in s
        ]
        if not re.search(rf"Assert failed.*model.sv:{line}\.", log):
            raise ValueError(out / "run.log")
        step = only(rf"failed assertion .*? at model.sv:{line}\.[^\n]+ step (\d+)", log)
        detail = f"expected at step {step}"
    print(out.name, task, verdict, detail, flush=True)


def inputs(model):
    decl = model.split("module arty_top_core_client(")[1].split("\n);")[0]
    return {
        name: f"{int(high or 0) + 1}'d0"
        for high, name in re.findall(r"\binput (?:\[(\d+):0\] )?(\w+)", decl)
    }


def simulate(out, source):
    out.mkdir(parents=True)
    raw = client(source, monitor=False)
    tb = (HERE / "client_tb.sv").read_text()
    quiet = ",\n    ".join(
        f".{name}({zero})"
        for name, zero in inputs(raw).items()
        if f".{name}(" not in tb
    )
    (out / "model.sv").write_text(raw + tb.replace("@QUIET@", quiet))
    with (out / "compile.log").open("w") as stream:
        subprocess.run(
            ["iverilog", "-g2012", "-s", "client_tb", "-o", "sim", "model.sv"],
            cwd=out,
            check=True,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    result = subprocess.run(
        ["vvp", "sim"], cwd=out, capture_output=True, text=True, timeout=30, check=False
    )
    (out / "run.log").write_text(result.stdout + result.stderr)
    result.check_returncode()
    passed = re.findall(
        r"^PASS scenario=(\d+) cycles=(\d+)$", result.stdout, re.MULTILINE
    )
    if [s for s, cycles in passed] != list("012345"):
        raise ValueError(out / "run.log")
    for scenario, cycles in passed:
        print("simulation", scenario, "PASS", cycles, "cycles", flush=True)


def scenario(model):
    # Restrict only witness searches. The induction sees every input sequence.
    pins = inputs(model)
    pins.update(
        clk_net="clk_net",
        time_rw="{80'd0,epoch}",
        arp_rsp_data="49'h1000000000001",
        arp_lookup_ready="1'b1",
        arp_rsp_valid="1'b1",
        req4_ready="1'b1",
    )
    return (
        model + "module scenario(input clk_net,input [15:0] epoch);\n"
        "  arty_top_core_client dut(\n"
        + ",\n".join(f"    .{key}({value})" for key, value in pins.items())
        + "\n  );\nendmodule\n"
    )


def cover(model, name):
    return (
        model.removesuffix("endmodule\n")
        + (HERE / f"cover-{name}.svh").read_text()
        + "endmodule\n"
    )


def mutate(model, old, new):
    if model.count(old) != 1:
        raise ValueError("mutation site not unique")
    return model.replace(old, new)


def controls(work, joined, peer):
    run(
        work / "drop-arp",
        mutate(joined, "{{7{1'b0}}, arp}", "8'd0"),
        "joined",
        4,
        task="bmc",
        failure="assert (route_pending == live)",
    )
    broken = mutate(
        joined,
        "assign finished = ((fcs | tail1) | abort);",
        "assign finished = (fcs | tail1);",
    )
    run(
        work / "drop-abort",
        broken,
        "joined",
        12,
        task="bmc",
        failure="assert (route_pending == live)",
    )
    broken = mutate(
        peer,
        "assign send_q4 = (((is_req & (~rebase_n))",
        "assign send_q4 = (((is_req & 1'b1)",
    )
    run(
        work / "stale",
        scenario(broken),
        "scenario",
        30,
        task="bmc",
        failure="if (rate_use) assert (ticket",
    )
    broken = mutate(
        peer,
        only(r"assign up1_addr = 128'b[01]+;", peer),
        "assign up1_addr = up0_addr;",
    )
    addr = only(r"assign up0_addr = (128'b[01]+);", peer)
    model = mutate(
        scenario(broken), ".meta_data(433'd0)", ".meta_data({1'b0," + addr + ",304'd0})"
    )
    run(
        work / "duplicate",
        model,
        "scenario",
        30,
        task="bmc",
        failure="assert ((server_slots_w &",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run without python -O")
    os.umask(0o077)
    work = args.work
    work.mkdir(parents=True)
    data = args.rtl.read_bytes()
    print("sha256", hashlib.sha256(data).hexdigest(), flush=True)
    source = data.decode()
    joined = runpy.run_path(str(HERE / "route.py"))["route"](source)
    peer = client(source)
    run(work / "client", peer, CORE + "_client", count=26)
    run(work / "route", joined, "joined", count=94)
    simulate(work / "sim", source)
    controls(work, joined, peer)
    # Replace only the previous Ethernet cover goals with the joined goals.
    base, removed = re.subn(r"^\s*cover \(.*?\);$", "", joined, flags=re.MULTILINE)
    if removed != 8:
        raise ValueError("unexpected Ethernet covers")
    run(work / "route-cover", cover(base, "route"), "joined", 24, task="cover", count=8)
    run(
        work / "client-cover",
        scenario(cover(peer, "client")),
        "scenario",
        40,
        task="cover",
        count=5,
    )


if __name__ == "__main__":
    main()
