#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the two ICMPv6 inputs and their two paired queues."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = runpy.run_path(str(HERE.parent / "s01-source-20270101/prove.py"))
credits = runpy.run_path(str(HERE.parent / "tx-admission-20261230/credits/run.py"))
run = src["run"]
extract = src["extract"]
core = src["core"]
once = src["once"]


def chain(text):
    taps = {
        "icmp6": "echo sending first echo_ok generating",
        "unreachable6": "sending control_active closed tx_st:2",
        "arb6": "st gr",
    }
    pairs = [
        ("ie6r", "ie6p", "producer", "forwarding"),
        ("ic6r", "ic6p", "mux_busy", "(arb6_st && !arb6_gr)"),
    ]
    return src["cone"](
        text, extract(text, core), taps, pairs, (HERE / "chain.svh").read_text()
    )


def inputs(text):
    parent = extract(text, core)
    inst = src["model"]["P02"]["instance"](parent, "icmp6")
    for label, link in (("meta", "i6m"), ("payload", "i6p")):
        for port in ("valid", "ready", "data"):
            assert f".{label}_{port}({link}_rx_{port})" in inst
    only = src["only"]
    rtl = ["`undef FORMAL"] + [
        only(r"^module arty_top_txhdl_chan" + suffix + r" #.*?^endmodule$", text)
        for suffix in ("", "_chain")
    ]
    rtl[-1] = once(
        rtl[-1],
        "endmodule",
        "always @(posedge clk) if (!rst) assert (first<=2 && second<=2);\nendmodule",
    )
    chunks = [
        only(
            r"^  function \[416:0\] i6m_unpack;.*?^  assign i6m_rx_data = .*?;$", parent
        )
    ]
    for name in ("i6p", "i6m", "ndres"):
        chunks.append(
            only(
                r"^  arty_top_txhdl_chan(?:_chain)? #\(\.W\(\d+\)\) "
                + name
                + r"_chan\(.*?^  \);",
                parent,
            )
        )
    rtl.append((HERE / "input.svh").read_text().replace("@INPUTS@", "\n".join(chunks)))
    return "\n".join(rtl)


def model(text, name):
    if name == "input":
        return "drain", inputs(text)
    if name == "chain":
        return "drain", chain(text)
    unit = core + "_" + {"mux": "unreachable6", "source": "icmp6"}[name]
    return unit, "`undef FORMAL\n" + extract(text, unit).rsplit("endmodule", 1)[0] + (
        HERE / (name + ".svh")
    ).read_text()


def static(text):
    credits["verify_wiring"](text)
    parent = extract(text, core)

    def inst(name):
        return src["model"]["P02"]["instance"](parent, name)

    cfg = extract(text, core + "_cfg")
    client = extract(text, core + "_client")
    for n in range(4):
        assert f"assign up{n}_v6 = 0;" in cfg
        for name in ("cfg", "client"):
            assert f".up{n}_v6(up{n}_v6)" in inst(name)
    for check in (
        "assign s_v6 = (c1 ? (c0 ? up3_v6 : up2_v6) : (c0 ? up1_v6 : up0_v6));",
        "assign send_v6 = ((fail & s_v6) & nd_resolve_ready);",
        "assign nd_resolve_valid = send_v6;",
    ):
        assert check in client
    assert ".nd_resolve_valid(ndres_tx_valid)" in inst("client")
    assert ".resolve_valid(ndres_rx_valid)" in inst("icmp6")
    ch = src["only"](
        r"^  arty_top_txhdl_chan #\(\.W\(128\)\) ndres_chan\(.*?^  \);", parent
    )
    for pin in (
        ".tx_valid(ndres_tx_valid)",
        ".rx_valid(ndres_rx_valid)",
        ".clk(clk_net)",
        ".rst(rst_net)",
    ):
        assert pin in ch


def main(z, s, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    compact = z.read_text()
    debug = s.read_text()
    for top in (compact, debug):
        static(top)
    for name in ("input", "source", "mux", "chain"):
        unit, rtl = model(compact, name)
        assert (unit, rtl) == model(debug, name)
        out = work / name
        run(out, rtl, depth=5, unit=unit)
        assert "successful proof by k-induction" in (out / "test/PASS").read_text()
        print(
            name,
            (out / "test/model/design_smt2.smt2")
            .read_text()
            .count("; yosys-smt2-assert "),
            "assertions",
            flush=True,
        )

        traces = (
            rtl
            if name == "input"
            else (
                rtl.rsplit("endmodule", 1)[0]
                + (HERE / (name + "_trace.svh")).read_text()
            )
        )
        run(
            work / (name + "_cover"),
            traces,
            "cover",
            25,
            covers={"mux": 6, "input": 2}.get(name, 3),
            unit=unit,
        )
        bad = {
            "input": (
                "assert (i6m_rx_valid && i6m_rx_data==old_m);",
                "assert (!i6m_rx_valid);",
            ),
            "source": (
                "if (nd[2]) assert (generating);",
                "if (nd[1]) assert (generating);",
            ),
            "mux": (
                "if (skipped_control && control_meta_valid && slot) assert (control_meta_ready);",
                "if (control_meta_valid && slot) assert (control_meta_ready);",
            ),
            "chain": (
                "if (!ic6r_rx_valid && ip_slot) assert (slot);",
                "if (!ic6r_rx_valid) assert (slot);",
            ),
        }
        run(
            work / (name + "_bad"), once(traces, *bad[name]), "bmc", 25, True, unit=unit
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
