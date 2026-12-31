#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the class reduction on the generated RTL and replay each class."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
MODULE = "arty_top_core_lat"
PRODUCT = "assign product = ({{13{1'b0}}, raw} * 32'b00000000000000000010101011110011);"
# The multiplier is a pure function of raw. Share its output between
# both instances, but leave all 32 bits free. Compare its inputs too.
PAIR = r"""
module pair(input [15:0] a, b, x, y, input [31:0] p,
            input signed_mode, input [63:0] route, output ok);
    wire [18:0] u = {3'b0, a} + {1'b0, x, 2'b00};
    wire [18:0] v = {3'b0, b} + {1'b0, y, 2'b00};
    wire [18:0] ra, rb;
    wire [15:0] qa, qb, wa, wb;
    wire [63:0] la, lb;
    wire same_class = u == v && (x == 0) == (y == 0);
    arty_top_core_lat i(.route(route),.signed_rw(signed_mode),.body_rw(x),
        .left(a),.mul(p),.count(ra),.budget(qa),.residue(wa),.latency(la));
    arty_top_core_lat j(.route(route),.signed_rw(signed_mode),.body_rw(y),
        .left(b),.mul(p),.count(rb),.budget(qb),.residue(wb),.latency(lb));
    assign ok = ra == u && rb == v &&
        (!same_class || (qa == qb && wa == wb && la == lb));
endmodule
"""


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected a unique match for {old}")
    return text.replace(old, new)


def prove(unit, work, mutant=False):
    # Cut the counter output, not the next-state logic. The original
    # state transitions are checked separately by clock/contract.sv.
    reduced = replace_once(unit, PRODUCT, "assign product = mul;")
    reduced = replace_once(reduced, f"module {MODULE}(", f"""module {MODULE}(
  input [15:0] left, input [31:0] mul, output [18:0] count,
  output [15:0] budget, output [15:0] residue,""")
    reduced = replace_once(reduced, "reg [15:0] remaining = 16'h0;", "wire [15:0] remaining = left;")
    reduced = replace_once(reduced, "remaining <= 0;", "")
    reduced = replace_once(reduced, "remaining <= (tick ? next_w : queued);", "")
    reduced = replace_once(reduced, "endmodule", """
  assign count = raw;
  assign budget = queued;
  assign residue = wait_w;
endmodule
""")
    (work / "pair.v").write_text(reduced + PAIR)
    cmd = "read_verilog -noautowire pair.v; prep -top pair -flatten; opt_clean -purge; " \
          "sat -verify -timeout 90 -prove ok 1"
    result = subprocess.run(["yosys", "-p", cmd], cwd=work, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if mutant:
        if result.returncode == 0 or "SAT proof finished - model found: FAIL" not in result.stdout:
            raise RuntimeError(result.stdout[-1500:])
        print("class dependence mutant rejected", flush=True)
        return
    if result.returncode or "SAT proof finished - no model found: SUCCESS" not in result.stdout:
        raise RuntimeError(result.stdout[-1500:])
    print("PASS reduction for arbitrary 16-bit counters and lengths", flush=True)


def simulate(unit, work, mutant=False):
    (work / "lat.v").write_text(unit)
    subprocess.run(["iverilog", "-g2012", "-s", "exact", "-o", "sim", "lat.v",
                    HERE / "exact.sv"], cwd=work, check=True)
    result = subprocess.run(["vvp", "sim"], cwd=work, capture_output=True, timeout=90)
    if mutant:
        if result.returncode == 0 or b"FATAL:" not in result.stdout or b"profile=" not in result.stdout:
            raise RuntimeError("no counterexample for altered arithmetic")
    elif result.returncode or result.stdout != (HERE / "exact.csv").read_bytes():
        raise RuntimeError(result.stdout[-500:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    top = parser.parse_args().top.read_text()
    unit, = re.findall(r"^module arty_top_core_lat\(.*?^endmodule$", top, re.S | re.M)
    with tempfile.TemporaryDirectory() as path:
        work = Path(path)
        prove(unit, work)
        # A low bit of the size must not matter once raw and presence agree.
        prove(replace_once(unit, "product + bias", "product + bias + {body_rw[0],7'b0}"),
              work, True)
        simulate(unit, work)
        print("PASS exact.csv", flush=True)
        for label, old, new in [
            ("scale", PRODUCT, PRODUCT.replace("0011);", "0010);")),
            ("bias", "product + bias", "product + bias - 1"),
            ("saturation", "? cap :", "? 32'b0 :"),
            ("busy", "busy ? (fixed", "1'b1 ? (fixed"),
        ]:
            simulate(replace_once(unit, old, new), work, True)
            print(label, "mutant rejected", flush=True)


if __name__ == "__main__":
    main()
