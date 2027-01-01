#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound service of a continuously offered prefix starting in any reachable MAC state."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
from drain import model
from store import once, run


def pack(top):
    data = top.read_text()

    def module(name):
        (unit,) = re.findall(
            r"^module " + name + r"\b.*?^endmodule$", data, re.MULTILINE | re.DOTALL
        )
        return unit

    core = module("arty_top_core_rx_path")
    chan = core[
        core.index("  wire [9:0] b_rx_data;") : core.index("  wire [37:0] d_tx_data;")
    ]
    chan = once(chan, "  wire w_rx_ready;", "  wire w_rx_ready = w_rx_valid;")
    pack = core[
        core.index("  arty_top_core_rx_path_pack pack(") : core.index(
            "  arty_top_core_rx_path_data data("
        )
    ]
    template = (HERE / "pack.svh").read_text()
    return "\n".join(
        [
            "`undef FORMAL",
            module("arty_top_txhdl_chan"),
            module("arty_top_core_rx_path_pack"),
            template.replace("@CHANNELS@", chan).replace("@PACK@", pack),
        ]
    )


def prove_rx(compact, sfd, work):
    # The shared store driver flattens submodules for the top named drain.
    text = pack(compact)
    if text != pack(sfd):
        raise ValueError("RX path")
    run(work / "pack", text, depth=5, unit="drain")
    run(work / "pack_end", text, "cover", 8, covers=1, unit="drain")
    run(
        work / "early",
        once(text, "pipe[2]==(w_rx_valid", "pipe[1]==(w_rx_valid"),
        "bmc",
        5,
        True,
        unit="drain",
    )


def main(compact, sfd, work):
    prove_rx(compact, sfd, work)
    prior = HERE.parent / "s01-tail-20270101"
    extract = runpy.run_path(str(prior / "prove.py"))["extract"]
    for name, monitor in [("icmp4", prior / "echo.svh"), ("icmp6", HERE / "ipv6.svh")]:
        unit = "arty_top_core_" + name
        body = extract(compact, unit)
        if body != extract(sfd, unit):
            raise ValueError(name)
        source = body + monitor.read_text()
        run(work / name, source, depth=2, unit=unit)
        run(work / (name + "_end"), source, "cover", 6, covers=2, unit=unit)
    base = HERE.parent / "tx-admission-20261230/proof"
    route = runpy.run_path(str(base / "run.py"))
    module = route["extract"](compact)
    if module != route["extract"](sfd) or not __debug__:
        raise ValueError("route")
    text = (
        module.removesuffix("endmodule\n")
        + (base / "route.svh").read_text()
        + (HERE / "rounds.svh").read_text()
        + "\nendmodule\n"
    )
    for mode in ("prove", "cover"):
        route["test"](text, work / "rounds", mode)
    route["test"](once(text, "arp ? 168", "arp ? 169"), work / "extra", "bmc", "FAIL")
    rtl = model(compact).rsplit("endmodule", 1)[0]
    if rtl != model(sfd).rsplit("endmodule", 1)[0]:
        raise ValueError("different MAC")
    rtl += (HERE / "mixed.svh").read_text()
    run(work / "mixed", rtl, depth=5, unit="drain", defines="-DETHERNET")
    for name in ["pack", "icmp4", "icmp6", "mixed"]:
        print(
            name,
            "assertions",
            (work / name / "test/model/design_smt2.smt2")
            .read_text()
            .count("; yosys-smt2-assert "),
        )
    # Constrain only reachability to simplify the first transfer. Let the
    # last word occupy each possible number of lanes on a 65-68 byte frame.
    witness = once(
        rtl,
        "    reg train = 0;",
        """    reg train = 0;
    always @(posedge clk) begin
        assume(!rst && offer && !mute);
        assume(word[1]==(prefix==64));
    end""",
    )
    witness = "\n".join(
        line
        for line in witness.splitlines()
        if "cover (" not in line
        or "cover (enter && !open && train)" in line
        or "cover (word[1]" in line
    )
    run(
        work / "lanes",
        witness,
        "cover",
        181,
        covers=5,
        unit="drain",
        defines="-DETHERNET",
    )
    mutant = once(rtl, "charge = 2*size(word)", "charge = 1*size(word)")
    run(work / "undercount", mutant, "bmc", 5, True, unit="drain", defines="-DETHERNET")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
