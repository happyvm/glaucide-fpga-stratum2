#!/usr/bin/env python3
"""Verify the emitted crc_word32 circuit with exact affine Boolean forms."""
import argparse
import hashlib
import itertools
import json
import subprocess
import tempfile
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WIDTHS = {"active": 1, "left": 3, "data": 32, "serial": 32, "parallel": 32}
PORTS = {"clk": 1, "rst": 1, "initial_rw": 32, "word": 32, "nminus1": 2}


def bits(value, width):
    return [(value >> i) & 1 for i in range(width)]


def reference(crc, word, length):
    """Reflected CRC register, one wire bit per iteration, no complement."""
    for byte in range(length):
        for i in range(8):
            feedback = crc[0] ^ word[24 - 8 * byte + i]
            crc = [x ^ (feedback if tap else 0)
                   for x, tap in zip(crc[1:] + [0], bits(0xEDB88320, 32))]
    return crc


def gate(kind, a, b=None, s=None):
    # Bit 0 is the constant term. Other bits are coefficients of distinct
    # Boolean inputs. None is unknown, including non-affine intermediate
    # values. Only an unconditionally masked unknown can disappear.
    if kind == "$_NOT_":
        return None if a is None else a ^ 1
    if kind == "$_AND_" or kind == "$_OR_":
        absorbing = int(kind == "$_OR_")
        if absorbing in (a, b):
            return absorbing
        if a == 1 - absorbing:
            return b
        if b == 1 - absorbing:
            return a
        return None
    if kind == "$_MUX_" and s in (0, 1):
        return (a, b)[s]
    if a is None or b is None:
        return None
    # mux(a,b,s) = a XOR (s AND (a XOR b)).
    delta = a ^ b
    if kind == "$_XOR_":
        return delta
    if kind == "$_MUX_" and delta in (0, 1):
        return a if not delta else (None if s is None else a ^ s)
    return None


class Circuit:
    def __init__(self, module):
        self.net = {k: v["bits"] for k, v in module["netnames"].items()}
        assert {k: len(v["bits"]) for k, v in module["ports"].items()} == PORTS
        assert all(v["direction"] == "input" and self.net[k] == v["bits"]
                   for k, v in module["ports"].items())
        self.dff, self.logic = {}, {}
        self.check = None
        for cell in module["cells"].values():
            op, ports = cell["type"], cell["connections"]
            if op == "$check":
                p = cell["parameters"]
                assert self.check is None and p["FLAVOR"] == "assert"
                assert int(p["TRG_ENABLE"], 2) == int(p["TRG_POLARITY"], 2) == 1
                assert ports["TRG"] == self.net["clk"]
                self.check = ports
            elif op == "$_DFF_P_":
                assert ports["C"] == self.net["clk"]
                q, = ports["Q"]
                assert q not in self.dff
                self.dff[q], = ports["D"]
            else:
                assert op in {"$_NOT_", "$_AND_", "$_OR_", "$_XOR_", "$_MUX_"}, op
                y, = ports["Y"]
                assert y not in self.logic
                self.logic[y] = (op, [ports[k][0] for k in ("A", "B", "S") if k in ports])
        assert self.check and len(self.dff) == sum(WIDTHS.values())
        assert set(self.dff) == {b for reg in WIDTHS for b in self.net[reg]}
        for reg, width in WIDTHS.items():
            assert module["netnames"][reg]["attributes"]["init"] == "0" * width

    def edge(self, state, inputs, reset, done=False, keep=None):
        values = {"0": 0, "1": 1, "x": None}
        for name, vec in (state | inputs | {"rst": [int(reset)]}).items():
            values.update(zip(self.net[name], vec, strict=True))

        @cache
        def read(bit):
            if bit in values:
                return values[bit]
            op, wires = self.logic[bit]
            return gate(op, *(read(w) for w in wires))

        assert [read(b) for b in self.check["EN"]] == [int(not reset)]
        if not reset:
            assert [read(b) for b in self.net["done"]] == [int(done)]
            assert [read(b) for b in self.net["step"]] == [int(not done and keep is None)]
            if keep is not None:
                assert [read(b) for b in self.net["crc_word_keep_i9"]] == bits(keep, 4)
            assert [read(b) for b in self.check["A"]] == [1], "emitted assertion"
        return {name: [read(self.dff[q]) for q in self.net[name]] for name in WIDTHS}


def prove(dut, report=print):
    variables = itertools.count(1)

    def fresh(width):
        return [1 << next(variables) for _ in range(width)]

    def inputs():
        return {"initial_rw": fresh(32), "word": fresh(32), "nminus1": fresh(2)}

    arbitrary = {name: fresh(width) for name, width in WIDTHS.items()}
    zero = {name: [0] * width for name, width in WIDTHS.items()}
    assert dut.edge(arbitrary, inputs(), True) == zero
    report("PASS reset from arbitrary state, 100 register bits, one clocked assertion")
    for n in range(1, 5):
        # Idle is a cut point. No other register contents are assumed.
        start = inputs() | {"nminus1": bits(n - 1, 2)}
        keep = (0b1000, 0b1100, 0b1110, 0b1111)[n - 1]
        state = dut.edge(arbitrary | {"active": [0]}, start, False, keep=keep)
        crc, word = start["initial_rw"], start["word"]
        expected = reference(crc, word, n)
        for k in range(1, n + 1):
            assert state["active"] == [1] and state["left"] == bits(n - k, 3)
            assert state["data"] == [0] * (8 * k) + word[:32 - 8 * k]
            assert state["serial"] == reference(crc, word, k), ("serial", n, k)
            assert state["parallel"] == expected, ("parallel", n, k)
            state = dut.edge(state, inputs(), False, done=(k == n))
        assert state["active"] == [0]
        report(f"PASS n={n} keep={keep:04b} done_edge={n+1}"
               " parallel=serial=reference (32 bits), returns idle")


def main():
    if not __debug__:
        raise SystemExit("Assertions required. Run Python without -O.")
    args = argparse.ArgumentParser()
    args.add_argument("--current", action="store_true", help="also check local formal_gen output")
    opts = args.parse_args()
    rtl = (HERE / "crc_word32.v").read_bytes()
    if opts.current:
        binary = ROOT / "target/release/formal_gen"
        assert subprocess.check_output([binary, "crc_word32"], timeout=10) == rtl, "RTL changed"
    print("crc_word32.v sha256", hashlib.sha256(rtl).hexdigest())
    print(subprocess.check_output(["yosys", "-V"], text=True, timeout=5).strip())
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        def yosys(script):
            return subprocess.check_output(["yosys", "-Q", "-T", "-p", script],
                                           cwd=tmp, text=True, timeout=15)

        def circuit(filename, source):
            Path(tmp, filename).write_bytes(source)
            yosys(f"read_verilog -formal {filename}; hierarchy -check -top crc_word32; "
                  "setattr -set keep 1 w:crc_word_keep_i9; "
                  "proc; opt_clean; techmap; opt_clean; check -assert; write_json bits.json")
            modules = json.loads(Path(tmp, "bits.json").read_bytes())["modules"]
            assert list(modules) == ["crc_word32"]
            return Circuit(modules["crc_word32"])

        prove(circuit("crc_word32.v", rtl))
        # Sensitivity control. Change one tap of bit 0 in the four-byte branch.
        changed = rtl.replace(b"initial_rw[0] ^ initial_rw[1]",
                              b"initial_rw[0] ^ initial_rw[2]", 1)
        assert changed != rtl
        mutant = circuit("mutant.v", changed)
        try:
            prove(mutant, report=lambda message: None)
        except AssertionError as error:
            assert error.args == (("parallel", 4, 1),), error
            print("PASS negative control, symbolic check rejected mutant in n=4 at edge 1")
        else:
            raise AssertionError("undetected mutation")
        log = yosys("read_verilog -formal mutant.v; prep -top crc_word32; "
                    "async2sync; chformal -lower; sat -falsify -prove-asserts -seq 6 "
                    "-set nminus1 3 -set initial_rw 2 -set word 0 -set rst 0 "
                    "-show serial,parallel,done")
        witness = {row[1]: int(row[3], 16) for row in map(str.split, log.splitlines())
                   if row[:1] == ["5"] and len(row) == 5 and row[1].startswith("\\")}
        assert witness == {"\\done": 1, "\\parallel": 0xAA09C88A, "\\serial": 0xAA09C88B}
        print("PASS negative control, SAT n=4 initial=2 word=0 done_edge=5"
              " parallel=aa09c88a serial=aa09c88b")


if __name__ == "__main__":
    main()
