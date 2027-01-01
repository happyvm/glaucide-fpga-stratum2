#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate a private mirror of the router and its five arbiters."""

import re
import sys
from pathlib import Path


def join(parts):
    return "{" + ",".join(parts) + "}"


def project(rtl):
    states = []
    inputs = []
    controls = []
    for unit in ["route", "uarb4", "uarb6", "arb4", "arb6", "tx_arb"]:
        module = "arty_top_core_" + unit
        block = rtl.split("module " + module + "(")[1].split("endmodule")[0]
        real = "dut.core." + unit + "."
        clone = "shadow_" + unit + "."
        regs = re.findall(r"^  reg (?:\[\d+:0\] )?(\w+) = ", block, re.MULTILINE)
        assert len(regs) == {"route": 8, "tx_arb": 9}.get(unit, 3)
        states.extend(real + r for r in regs)
        ports = []
        outputs = []
        for direction, name in re.findall(
            r"\b(input|output) (?:\[\d+:0\] )?(\w+)", block.split(");")[0]
        ):
            value = real + name
            if direction == "output":
                if not name.endswith("_data"):
                    outputs.append(name)
                value = ""
            elif name.endswith("_data"):
                if name == "meta_data":
                    value = join([value + "[352]", "336'b0", value + "[15:0]"])
                elif name == "r1_data" and unit.startswith("uarb"):
                    value = value + "[15:0]"
                elif re.fullmatch(r"(p\d|reply)_data", name):
                    value = join([value + "[1]", "1'b0"])
                else:
                    value = "'0"
            if direction == "input" and name != "clk_net" and value != "'0":
                # Log just the controlling bits, never the addresses or payload.
                inputs.extend(re.findall(r"dut\.core\.\w+\.\w+(?:\[[\d:]+\])?", value))
            ports.append(f".{name}({value})")
        assert outputs and len(ports) > 10
        print(f"{module} shadow_{unit}(" + ",".join(ports) + ");")
        controls.extend(real + o for o in outputs)
        for key in regs + outputs:
            print(
                f'always @(posedge net) if (!rst && {real + key}!=={clone + key}) $fatal(1,"{unit}.{key}");'
            )
    print("always @(posedge net) if (!rst && |offers && ntp>=40)")
    print(
        '  $display("LOOP %0d %x %x %x",$time,'
        + ",".join(map(join, (states, inputs, controls)))
        + ");"
    )


if __name__ == "__main__":
    project(Path(sys.argv[1]).read_text())
