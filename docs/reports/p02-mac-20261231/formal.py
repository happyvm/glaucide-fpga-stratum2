#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check owner selection and header/payload pairing in the actual split RTL."""

import re
import runpy
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
helpers = runpy.run_path(str(HERE.parent / "tx-admission-20261230/credits/run.py"))
extract = helpers["extract"]


def arb(name):
    eth = name == "tx_arb"
    n, pre, out, ctl = (4, "h", "hdr", "arp") if eth else (2, "r", "req", "control")

    def vector(pattern):
        return ",".join(pattern.format(i=i) for i in reversed(range(n)))

    checks = []
    for i in range(n):
        checks.append(
            f"if (grants[{i}]) assert ({pre}{i}_valid && {out}_data == {pre}{i}_data);"
        )
        checks.append(f"if (beats[{i}]) assert (payload_data == p{i}_data);")
    return {
        "N": str(n),
        "ELIGIBLE": f"({pre}0_valid && !reserve) || "
        + " || ".join(f"{pre}{i}_valid" for i in range(1, n)),
        "OUT": out,
        "CONTROL": ctl,
        "GRANTS": vector(pre + "{i}_ready"),
        "BEATS": vector("p{i}_ready"),
        "OFFERS": vector("p{i}_valid"),
        "CHECKS": "\n  ".join(checks),
        "COVERS": "\n    ".join(f"cover (grants[{i}]);" for i in range(n)),
    }


def ip(name):
    if name == "ipv4_tx":
        return {
            "BITS": "160",
            "BYTES": "20",
            "LENGTH": "req_data[15:0]",
            "PROTO": "req_data[23:16]",
            "DEST": "req_data[103:56]",
            "TYPE": "0800",
            "SHIFT": "{ha,hb}",
            "SNAPSHOT": "{16'h4500,offered_len+16'd20,16'd0,16'h4000,8'd64,8'd17,ck,local_ip,req_data[55:24]}",
        }
    return {
        "BITS": "320",
        "BYTES": "40",
        "LENGTH": "req_data[23:8]",
        "PROTO": "req_data[31:24]",
        "DEST": "req_data[335:288]",
        "TYPE": "86dd",
        "SHIFT": "{ha,hs,hd}",
        "SNAPSHOT": "{32'h60000000,offered_len,8'd17,req_data[7:0],req_data[159:32],req_data[287:160]}",
    }


def model(source, name):
    text = extract(source, "arty_top_core_" + name)
    if name.endswith("_tx"):
        monitor = (HERE / "ip.svh").read_text()
        params = ip(name)
    else:
        monitor = (HERE / "arb.svh").read_text()
        params = arb(name)
    for k, v in params.items():
        monitor = monitor.replace("@" + k, v)
    if re.search("@[A-Z]", monitor):
        raise ValueError(name)
    return (
        "`undef FORMAL\n" + text.removesuffix("endmodule\n") + monitor + "endmodule\n"
    )


def check(folder, unit, text, task, depth, assumes):
    folder.mkdir(parents=True)
    (folder / "unit.sv").write_text(text)
    (folder / "test.sby").write_text(f"""[options]
mode {task}
depth {depth}
timeout 150
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire unit.sv
prep -top {unit}
[files]
unit.sv
""")
    with (folder / "log").open("w") as stream:
        subprocess.run(
            ["sby", "test.sby"],
            cwd=folder,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
        )
    result = folder / "test"
    log = (folder / "log").read_text()
    if not (result / "PASS").exists():
        raise ValueError(folder)
    il = (result / "model/design.il").read_text()
    if il.count('FLAVOR "assume"') != assumes:
        raise ValueError(folder / "log")
    if task == "prove":
        if "successful proof by k-induction." not in log:
            raise ValueError(folder)
        count = len(
            ET.parse(result / "test.xml").findall('.//testcase[@type="ASSERT"]')
        )
        if count == 0:
            raise ValueError(folder)
    else:
        count = log.count("Reached cover statement in step")
        if count != text.rsplit("// SPDX-License-Identifier: Apache-2.0", 1)[1].count(
            "cover ("
        ):
            raise ValueError((folder, count))
    print(unit, task, depth, count, assumes, "PASS", flush=True)


def main(top, work):
    text = top.read_text()
    helpers["verify_wiring"](text)
    for link in ("ut4p", "ut6p", "a4p", "a6p", "p1", "p2", "ep", "ef", "fast_words"):
        helpers["only"](rf"^  arty_top_txhdl_chan #\(\.W\(38\)\) {link}_chan\(", text)
    fifo = helpers["only"](r"^module arty_top_txhdl_chan #.*?(?=^endmodule$)", text)
    if fifo.count("parameter W = 1)") != 1:
        raise ValueError("FIFO width")
    fifo = fifo.replace("parameter W = 1)", "parameter W = 38)")
    for task in ("prove", "cover"):
        check(
            work / "fifo" / task,
            "arty_top_txhdl_chan",
            fifo + (HERE / "fifo.svh").read_text() + "endmodule\n",
            task,
            2 if task == "prove" else 6,
            0,
        )
    for name in ["arb4", "arb6", "tx_arb", "ipv4_tx", "ipv6_tx"]:
        data = model(text, name)
        for task in ("prove", "cover"):
            check(
                work / name / task,
                "arty_top_core_" + name,
                data,
                task,
                2 if task == "prove" else (34 if name.endswith("_tx") else 6),
                3 if name.endswith("_tx") else 0,
            )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
