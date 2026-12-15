#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the step mask in the generated Arty split-clock receiver with Yosys."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def check(receiver, options):
    with tempfile.TemporaryDirectory() as work:
        Path(work, "step.v").write_text(receiver, encoding="utf-8")
        script = (
            "read_verilog -formal -sv step.v; prep -top arty_top_core_command_receive; "
            "async2sync; chformal -lower; sat -prove-asserts " + options
        )
        subprocess.run(["yosys", "-q", "-p", script], cwd=work, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verilog", type=Path, help="arty_top.v generated with --split-clocks")
    args = parser.parse_args()
    # Keep unrelated modules (including provisioned keys) out of the proof.
    top = args.verilog.read_text(encoding="utf-8")
    start = top.index("module arty_top_core_command_receive(")
    receiver = top[start:top.index("endmodule", start)] + "endmodule\n"
    clear = "if (clear) begin"
    if receiver.count(clear) != 1 or "prepared steps are zero between pulses" not in receiver:
        parser.error("expected a masked step receiver and its formal assertion")
    check(receiver, "-verify -tempinduct -seq 2")
    # Require a counterexample when a nonzero step can persist. This also
    # catches predicates rendered always true by Verilog expression sizing.
    broken = receiver.replace(clear, "if (1'b0) begin")
    check(broken, "-falsify -seq 4")
    print("PASS: prepared step proved by induction and stuck step detected")


if __name__ == "__main__":
    main()
