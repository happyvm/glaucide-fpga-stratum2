#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the two descriptor limits and service at the IP multiplexer."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = runpy.run_path(str(HERE.parent / "s01-source-20270101/prove.py"))


def model(top, f):
    def taps(text, parent, ports, pairs, monitor):
        ports["arb" + f] += " rr"
        ports["ipv" + f + "_tx"] += " cnt:" + ("5" if f == "4" else "6")
        ports["udp" + f + "_tx"] += " oc:8"
        return src["cone"](text, parent, ports, pairs, monitor)

    import types

    lane = types.FunctionType(src["lane"].__code__, dict(src, cone=taps))
    block = lane(top, f)
    extra = (
        (HERE / "queue.svh")
        .read_text()
        .replace("@F", f)
        .replace("@H", "1" if f == "4" else "2")
    )
    return block.rsplit("endmodule", 1)[0] + extra


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for f in "46":
        rtl = model(compact, f)
        assert rtl == model(sfd, f)
        run = src["run"]
        run(work / f, rtl, depth=7, unit="drain")
        assert "successful proof by k-induction" in (work / f / "test/PASS").read_text()
        print(
            f,
            (work / f / "test/model/design_smt2.smt2")
            .read_text()
            .count("; yosys-smt2-assert "),
            "assertions",
        )
        marker = rtl.rindex("// SPDX-License-Identifier:")
        bench = (
            re.sub(r"^\s*cover \(.*?;", "", rtl[:marker], flags=re.MULTILINE)
            + rtl[marker:]
        )
        if f == "6":
            guide = (HERE / "guide.svh").read_text()
            if "input nud_valid," in rtl:
                # The local Echo witness does not need parallel DAD/NUD.
                # Specialize only cover and the negative control after induction.
                (dad,) = re.findall(r"\.dad_transmits\((\w+)\)", rtl)
                guide = guide.replace(
                    "    assume (!cq6_rx_valid",
                    f"""    // Select ordinary Echo unicast, with no neighbour-control traffic.
    assume (!nud_valid && !nd_sfd && phy_online && {dad}==0);
    assume (i6m_rx_data[416:289]==128'hfe800000000000000000000000000002);
    assume (!cq6_rx_valid""",
                )
            bench = bench.rsplit("endmodule", 1)[0] + guide
        run(work / (f + "_cover"), bench, "cover", 28, covers=2, unit="drain")
        run(
            work / (f + "_bad"),
            src["once"](bench, "&& slot && skipped", "&& slot"),
            "bmc",
            25,
            True,
            unit="drain",
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
