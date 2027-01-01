# SPDX-License-Identifier: Apache-2.0
"""Exhaustive CRC checks on the two combinational expressions inside eth_tx_fcs."""

import json
import re
import subprocess
import sys
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "crc-word32-20261230"))
from prove import bits, gate, reference


def partition(source):
    expressions = []
    for output, substitute in [("next_w", "crc_input"), ("pad_next", "crc_zeros")]:
        (line,) = re.findall(r"^  assign " + output + r" = .*;$", source, re.MULTILINE)
        expressions.append(line)
        source = source.replace(line, f"  assign {output} = {substitute};")
    return (
        source,
        """module functions(input [31:0] base, crc, crc_word_data_1,
input [3:0] crc_word_keep_2, output [31:0] next_w, pad_next);
"""
        + "\n".join(expressions)
        + "\nendmodule\n",
    )


def evaluate(work, source):
    work.mkdir(parents=True)
    (work / "functions.v").write_text(source)
    subprocess.run(
        [
            "yosys",
            "-q",
            "-p",
            (
                "read_verilog -noautowire functions.v; hierarchy -check -top functions; "
                "proc; opt_clean; techmap; opt_clean; check -assert; write_json bits.json"
            ),
        ],
        check=True,
        cwd=work,
    )
    unit = json.loads((work / "bits.json").read_text())["modules"]["functions"]
    ports = {name: port["bits"] for name, port in unit["ports"].items()}
    drivers = {}
    for cell in unit["cells"].values():
        op, wires = cell["type"], cell["connections"]
        if op not in {"$_NOT_", "$_AND_", "$_OR_", "$_XOR_", "$_MUX_"}:
            raise ValueError(op)
        (y,) = wires["Y"]
        drivers[y] = (op, [wires[key][0] for key in ("A", "B", "S") if key in wires])
    for n in range(1, 5):
        result = check_mask(n, ports, drivers)
        if result:
            return result
    return None


def check_mask(n, ports, drivers):
    # Separate symbolic bits for both CRC registers and the data. Constant
    # bit zero represents the affine offset in the symbolic coefficient mask.
    seed = [1 << i for i in range(1, 97)]
    inputs = {
        "base": seed[:32],
        "crc": seed[32:64],
        "crc_word_data_1": seed[64:],
        "crc_word_keep_2": bits(16 - (1 << (4 - n)), 4),
    }
    values = {"0": 0, "1": 1, "x": None}
    for name, val in inputs.items():
        values.update(zip(ports[name], val, strict=True))

    @cache
    def resolve(bit):
        if bit in values:
            return values[bit]
        op, signals = drivers[bit]
        return gate(op, *(resolve(i) for i in signals))

    for name, want in [
        ("next_w", reference(seed[:32], seed[64:], n)),
        ("pad_next", reference(seed[32:64], [0] * 32, 4)),
    ]:
        if [resolve(i) for i in ports[name]] != want:
            return name, n
    return None


def prove_crc(work, functions):
    error = evaluate(work / "crc", functions)
    if error:
        raise ValueError(error)
    print("CRC data 1..4 and padding PASS")
    for name, signal in [("next_w", "base"), ("pad_next", "crc")]:
        mutant = functions.replace(
            signal + "[0] ^ " + signal + "[1]", signal + "[0] ^ " + signal + "[2]", 1
        )
        result = evaluate(work / name, mutant)
        if result is None or result[0] != name:
            raise ValueError(name)
        print(name, "rejected")
