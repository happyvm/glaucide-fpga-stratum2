# SPDX-License-Identifier: Apache-2.0
"""Run the joined path with ordinary simulations and synthetic test vectors."""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "tx-admission-20261230/ndp"))
from ndp import request


def simulate(model, work, signed):
    work.mkdir(parents=True)
    tb = (HERE / "path_tb.sv").read_text()
    decl = model.split("module path(\n")[1].split("\n);")[0]
    quiet = ",\n    ".join(
        f".{name}({int(high or 0) + 1}'d0)"
        for high, name in re.findall(r"input (?:\[(\d+):0\] )?(\w+)", decl)
        if f".{name}(" not in tb
    )
    tb = tb.replace("@QUIET@", quiet).replace("@SIGNED@", str(int(signed)))
    (work / "test.sv").write_text(model + tb)
    with (work / "requests.hex").open("w") as stream:
        for i, typ in enumerate(["n4", "s4", "n6", "s6"], 1):
            body = request(i, typ)[1][28 if typ.endswith("4") else 48 :]
            if len(body) != (68 if typ.startswith("s") else 48):
                raise ValueError(typ)
            body = body.ljust(68, b"\0")
            for n in range(0, 68, 4):
                print(body[n : n + 4].hex(), file=stream)
    with (work / "run.log").open("w") as log:
        for cmd in [
            ["iverilog", "-g2012", "-s", "path_tb", "-o", "test", "test.sv"],
            ["vvp", "test"],
        ]:
            subprocess.run(
                cmd,
                cwd=work,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=80,
            )
    observed = []
    for line in (work / "run.log").read_text().splitlines():
        if line.startswith("PASS "):
            case, ip, words, output, pause, stalls = map(int, line.split()[1:])
            if (
                output != words + 2
                or pause != (120 if words == 17 else 0)
                or not stalls
            ):
                raise ValueError(line)
            observed.append((case, ip, words))
    required = [(0, 4, 12)] + [
        (case, ip, words)
        for ip in [4, 6]
        for case in range(1, 9)
        for words in ([12, 17] if signed else [12])
        if case != 5 or words == 17
    ]
    if observed != required:
        raise ValueError(work / "run.log")
    return len(observed)
