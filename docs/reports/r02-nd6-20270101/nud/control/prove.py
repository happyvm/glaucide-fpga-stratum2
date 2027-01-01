#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the SFD owner, probe spacing and multicast path on generated NET modules."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parents[1]
tx = runpy.run_path(str(ND / "confirmed/formal/prove.py"))
guard = runpy.run_path(str(ND / "guard/formal/prove.py"))
client = runpy.run_path(str(ND / "client/prove.py"))
run = client["run"]
replace = tx["replace_once"]


def producer(top, probes=False):
    body = tx["model"](top)
    body = replace(body, "  input [7:0] dad_transmits,\n", "")
    body = replace(body, "\n);", "\n);\n  wire [7:0] dad_transmits = 0;")
    if probes:
        props = (HERE / "probes.svh").read_text()
        return body + props, props.count("assert (")
    body = replace(body, "  input nud_valid,\n", "")
    body = replace(body, "\n);", "\n);\n  wire nud_valid = 0;")
    # Keep the original deadline, SFD and retry monitor. Its old
    # learning channel now denotes a completed resolution only.
    props = tx["monitor"]("check").replace("@LAST@", str(tx["REAL"]))
    props = props.replace("learn_valid", "f_insert")
    props = replace(props, "&& src == target", "&& src != 0 && src == target")
    props = replace(
        props, "learn_data == {resolving", "learn_data[181:4] == {resolving"
    )
    props = replace(
        props,
        "always @(posedge clk_net) begin",
        (HERE / "producer.svh").read_text() + "\nalways @(posedge clk_net) begin",
    )
    return body + props, props.count("assert (")


def main(compact, sfd, work):
    data = [p.read_text() for p in (compact, sfd)]
    probes = [producer(t, True) for t in data]
    assert probes[0] == probes[1]
    model, count = probes[0]
    print("probes", tx["digest"](model), flush=True)
    run(work / "probes", model, tx["UNIT"], depth=3, count=count)
    raw = [producer(t) for t in data]
    assert raw[0] == raw[1]
    model, count = raw[0]
    print("producer", tx["digest"](model), flush=True)
    run(work / "producer", model, tx["UNIT"], depth=3, count=count)
    monitors = ND / "guard/formal"
    for profile, source in zip(("compact", "sfd"), data):
        unit = client["UNIT"]
        core = guard["extract"](source, unit)
        properties = (HERE / "client.svh").read_text()
        model = core.removesuffix("endmodule\n") + properties
        print(profile, tx["digest"](model), flush=True)
        run(work / profile, model, unit, depth=3, count=properties.count("assert ("))

        # Repeat the original per-neighbor SFD guard proof for the IPv6
        # upstream profile. Its single interface has local DAD disabled.
        props = (monitors / "client.svh").read_text()
        run(
            work / (profile + "-guard"),
            core.removesuffix("endmodule\n") + props,
            unit,
            depth=3,
            count=props.count("assert ("),
        )
        product = guard["link"](source)
        product = replace(
            product, ".dad_transmits(f_in_dad_transmits)", ".dad_transmits(8'd0)"
        )
        product = replace(product, ".phy_online(f_in_phy_online)", ".phy_online(1'b1)")
        # A unicast probe has no outstanding multicast command in the client.
        product = replace(
            product,
            "assign f_busy = waiting || rs0 || rs1 || solicitation;",
            "assign f_busy = waiting || (!nud_tx && (rs0 || rs1 || solicitation));",
        )
        boundary = "endmodule\nmodule " + unit
        lemmas = (
            monitors / "producer.svh"
        ).read_text() + "always @(posedge clk_net) assert (!dad_tx && !dad_waiting);\n"
        lemmas += (HERE / "ownership.svh").read_text()
        props = (monitors / "product.svh").read_text()
        model = replace(product, boundary, lemmas + boundary) + props
        print(profile, "linked", tx["digest"](model), flush=True)
        run(
            work / (profile + "-linked"),
            model,
            unit,
            depth=2,
            count=(lemmas + props).count("assert ("),
        )
        if profile == "compact":
            # Replay the original multicast-only traces.
            for key, value in (("valid", "1'b0"), ("ip", "128'b0"), ("mac", "48'b0")):
                product = replace(
                    product, f".nud_{key}(f_in_nud_{key})", f".nud_{key}({value})"
                )
            guard["witnesses"](work, product)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(*map(Path, sys.argv[1:]))
