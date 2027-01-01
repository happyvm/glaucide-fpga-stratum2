#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check producer handshakes and the service of a prefix of minimum frames."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
from drain import model
from store import once, run


def extract(top, unit):
    (rtl,) = re.findall(
        r"^module " + unit + r"\(.*?(?=^endmodule$)",
        top.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    return "`undef FORMAL\n" + rtl


def design(top, unit):
    if unit == "drain":
        return model(top).rsplit("endmodule", 1)[0]
    return extract(top, unit)


def main(compact, sfd, work):
    for name, unit in [
        ("pace", "drain"),
        ("echo", "arty_top_core_icmp4"),
        ("quote", "arty_top_core_unreachable6"),
    ]:
        body = design(compact, unit)
        if body != design(sfd, unit):
            raise ValueError(name)
        rtl = body + (HERE / f"{name}.svh").read_text()
        defs = "-DETHERNET" if name == "pace" else ""
        run(work / name, rtl, depth=5 if name == "pace" else 2, unit=unit, defines=defs)
        print(
            name,
            (work / name / "test/model/design_smt2.smt2")
            .read_text()
            .count("; yosys-smt2-assert "),
        )
        if name == "pace":
            # Constrain only the independent reachability campaign.
            example = once(
                rtl,
                "    reg started = 0;",
                """    reg started = 0;
    always @(posedge clk) begin
        assume(!rst && offer && mute && word=={32'b0,4'hf,prefix==60,1'b0});
    end""",
            )
            example = "\n".join(
                line
                for line in example.splitlines()
                if "cover (" not in line or "cover (started" in line
            )
            run(
                work / "restart",
                example,
                "cover",
                180,
                covers=1,
                unit=unit,
                defines=defs,
            )
            mutant = once(rtl, "(enter ? 26 : 0)", "(enter ? 25 : 0)")
            run(work / "first_cost", mutant, "bmc", 30, True, unit=unit, defines=defs)
        if name == "echo":
            run(work / "body", rtl, "cover", 5, covers=2, unit=unit)
            mutant = once(
                rtl, "payload_data[5:2]}, payload_data[1]}", "payload_data[5:2]}, 1'b0}"
            )
            run(work / "lost_end", mutant, "bmc", 5, True, unit=unit)
        if name == "quote":
            run(work / "local", rtl, "cover", 10, covers=3, unit=unit)
            mutant = once(rtl, "16'b0000010010101000", "16'b0000010010101001")
            run(work / "oversize", mutant, "bmc", 3, True, unit=unit)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
