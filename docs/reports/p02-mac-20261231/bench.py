# SPDX-License-Identifier: Apache-2.0
"""Join the generated IP and Ethernet instances up to the MII pins."""

import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
import wire

helpers = runpy.run_path(str(HERE.parent / "tx-admission-20261230/credits/run.py"))
only = helpers["only"]


def assemble(top):
    rtl = top.read_text()
    helpers["verify_wiring"](rtl)
    # Reuse the lot 26 flattening of the TX domains and the real signal names.
    fragment = wire.assemble(top)
    section = only(r"(^wire \[63:0\] eh_rx_data;.*?)(?=^    // Port 3)", fragment)
    section = re.sub(
        r"^assign (?:[hp][12]_rx|(?:grant|take)\[[12]\]).*?\n",
        "",
        section,
        flags=re.MULTILINE,
    )
    section = section.replace("=head[0];", "=head[0][63:0];")
    items = [section]
    instances = []

    def declare(link, width, sides):
        for side in sides:
            signal = f"{link}_{side}"
            items.append(
                f"wire [{width - 1}:0] {signal}_data; wire {signal}_valid,{signal}_ready;"
            )

    def connect(link, width):
        declare(
            link, width, ["tx"] if link in ["h1", "h2", "p1", "p2"] else ["tx", "rx"]
        )
        raw = only(
            rf"^  arty_top_txhdl_chan #\(\.W\(\d+\)\) {link}_chan\(.*?^  \);", rtl
        )
        if f".tx_data({link}_compact_tx_data)" in raw:
            items.append(
                only(
                    rf"^  // {link}: \d+ -> \d+ bits per slot\n(.*?)^`ifdef CHECK_METADATA",
                    rtl,
                )
            )
        items.append(raw)

    # Inject control packets at the IP arbiter, downstream of ICMP arbitration.
    control4 = "ic4" if "arty_top_core_unreachable4" in rtl else "ie4"
    for f, ctrl, port, width in [("4", control4, 1, 104), ("6", "ic6", 2, 336)]:
        for unit in ("arb" + f, "ipv" + f + "_tx"):
            instances.append(only(rf"^  arty_top_core_{unit} {unit}\(.*?^  \);", rtl))
        for bus, size in [("r", width), ("p", 38)]:
            for pre in ("ut", "a"):
                connect(pre + f + bus, size)
            connect(("h" if bus == "r" else "p") + str(port), 64 if bus == "r" else 38)
            declare(ctrl + bus, size, ["rx"])
            for lane, net in [
                (2 * port - 1, ctrl + bus + "_rx"),
                (2 * port, "ut" + f + bus + "_tx"),
            ]:
                value, valid, ready = (
                    ("head", "request", "grant")
                    if bus == "r"
                    else ("data", "sending", "take")
                )
                gate = f" && {net}_ready" if lane % 2 == 0 else ""
                items.append(
                    f"assign {net}_data={value}[{lane}][{size - 1}:0]; assign {net}_valid={valid}[{lane}]{gate}; assign {ready}[{lane}]={net}_ready;"
                )
    cfg = helpers["extract"](rtl, "arty_top_core_cfg")
    tb = (HERE / "mac.sv").read_text()
    for signal, key in [("local_ip4", "IP"), ("local_mac", "MAC")]:
        tb = tb.replace(
            "@" + key, only(rf"^  assign {signal} = (\d+\x27b[01]+);$", cfg)
        )
    return tb.replace("// NETLIST", "\n".join(items + instances))


def compile_tb(top, work):
    work.mkdir(parents=True)
    tb = work / "mac.sv"
    tb.write_text(assemble(top))
    with (work / "compile.log").open("w") as stream:
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "mac",
                "-o",
                work / "mac",
                top,
                wire.DEBUG,
                tb,
            ],
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
        )
