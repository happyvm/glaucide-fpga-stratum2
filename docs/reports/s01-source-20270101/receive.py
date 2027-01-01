#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Backward progress of a missing ICMP payload word, through each receive stage."""

import sys
from pathlib import Path

from prove import HERE, core, extract, once, only, run


def monitor(top, name):
    text = top.read_text()
    if name == "queue":
        src = only(r"^module arty_top_txhdl_chan #.*?^endmodule$", text)
        src = once(src, "parameter W = 1", "parameter W = 38")
        return "`undef FORMAL\n" + once(
            src, "endmodule", (HERE / "queue.svh").read_text()
        ), "arty_top_txhdl_chan"
    if name == "bridge":
        unit = core + "_word_rx_cross"
        src = extract(text, unit)
        src = once(src, "  input clk,", "  input clk, input f_w, input f_r,")
        src = once(
            src, "always @(posedge clk) begin", "always @(posedge clk) if (f_w) begin"
        )
        src = once(
            src,
            "always @(posedge clk_net) begin",
            "always @(posedge clk) if (f_r) begin",
        )
        shared = (
            (HERE.parent / "store-20261231/cross.svh")
            .read_text()
            .split("`ifdef WITNESSES")[0]
        )
        return "`undef FORMAL\n" + once(
            src, "endmodule", shared + (HERE / "bridge.svh").read_text()
        ), unit
    stage = name.split(":")[0]
    unit = core + "_" + stage
    src = extract(text, unit)
    skip = "1'b0"
    if stage == "rx_path_data":
        # No content claim. Leave the synchronized Gray source arbitrary.
        src = once(src, "  input clk_rx,", "  input clk_rx, input [11:0] sample,")
        src = once(src, "wgray_r1 <= wgray;", "wgray_r1 <= sample;")
        mon = (HERE / "memory.svh").read_text().replace("one<=wgray;", "one<=sample;")
        return "`undef FORMAL\n" + once(src, "endmodule", mon), unit
    if stage in ("icmp4", "icmp6"):
        mon = (
            (HERE / "echo.svh")
            .read_text()
            .replace("@MODE", "echo" if stage == "icmp6" else "reply")
        )
        return "`undef FORMAL\n" + once(src, "endmodule", mon), unit
    if stage.endswith("prefix"):
        i, o, state = "inp", "out", "tail_w || (body_w && started)"
    elif stage.endswith("core"):
        i, o, state = "words", "iw", "active && icmp && started"
        skip = "words_ready && !words_data[1]"
    elif stage.endswith("classify"):
        i, o, state = (
            ("words", "vp", "active && v4 && started")
            if name.endswith("4")
            else ("words", "sp", "active && v6 && started")
        )
    elif stage == "fcs":
        i, o, state = "inp", "out", "held && !first_out && started"
    else:
        assert stage == "rx_path_egress"
        i, o, state = "words", "frames", "infr && started"
    clk, rst = ("clk", "rst") if stage == "rx_path_egress" else ("clk_net", "rst_net")
    mon = (HERE / "rx.svh").read_text()
    if stage.endswith("core"):
        mon = mon.replace(
            "assert (!emitting", "assert (!(icmp && udp)); assert (!emitting"
        )
    if stage.endswith("classify"):
        mon = mon.replace(
            "assert (!emitting",
            "assert (!(v4 && v6) && !(arp && (v4 || v6))); assert (!emitting",
        )
    for key, val in {
        "CLK": clk,
        "RESET": rst,
        "STATE": state,
        "I": i,
        "O": o,
        "SKIP": skip,
    }.items():
        mon = mon.replace("@" + key, val)
    if stage == "fcs":
        mon = once(mon, "endmodule", (HERE / "fcs_extra.svh").read_text() + "endmodule")
    return "`undef FORMAL\n" + once(src, "endmodule", mon), unit


def main(compact, sfd, work):
    stages = [
        "rx_path_data",
        "icmp4",
        "icmp6",
        "queue",
        "ipv4_rx_core",
        "ipv6_rx_core",
        "ipv4_rx_prefix",
        "ipv6_rx_prefix",
        "eth_rx_classify:4",
        "eth_rx_classify:6",
        "eth_rx_prefix",
        "fcs",
        "rx_path_egress",
        "bridge",
    ]
    for name in stages:
        rtl, unit = monitor(compact, name)
        assert (rtl, unit) == monitor(sfd, name)
        folder = work / name.replace(":", "_")
        run(folder, rtl, depth=16 if name == "bridge" else 4, unit=unit)
        smt = (folder / "test/model/design_smt2.smt2").read_text()
        assert "successful proof by k-induction" in (folder / "test/PASS").read_text()
        print(name, "assertions", smt.count("; yosys-smt2-assert "))
        run(
            work / (folder.name + "_cover"),
            rtl,
            "cover",
            24,
            covers=2 if name in ("bridge", "rx_path_data") else 1,
            unit=unit,
        )
        controls = {
            "queue": ("rx_valid || prior_gap", "rx_valid"),
            "rx_path_data": ("valid || rgray==three", "valid || rgray==two"),
        }
        if name in controls:
            run(
                work / (name + "_bad"),
                once(rtl, *controls[name]),
                "bmc",
                6,
                True,
                unit=unit,
            )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
