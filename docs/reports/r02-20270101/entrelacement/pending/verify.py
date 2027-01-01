#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check retention of a poll nonce and attribution of T1 on the two NET clients."""

import hashlib
import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[2] / "s01-calendar-20270101/prove.py"))
CLIENT = "arty_top_core_client"


def model(top):
    rtl = BASE["unit"](top, CLIENT)
    (pins,) = re.findall(
        rf"^  {CLIENT} client\((.*?)\n  \);", top, re.MULTILINE | re.DOTALL
    )
    for signal, source in (
        ("tx_stamp", "tx_stamp"),
        ("stamp_present", "client_present"),
        ("tx_period", "tx_period"),
    ):
        assert f".{signal}({source})" in pins
    # Copy only the 4 upstream tuples into the private harness.
    profile = []
    ips = set()
    for i in range(4):
        fields = {}
        for label in ("addr", "v6", "en"):
            signal = f"up{i}_{label}"
            (literal,) = re.findall(
                rf"^  assign {signal} = ((?:128'b)?[01]+);$", top, re.MULTILINE
            )
            profile.append(f"assume({signal} == {literal});")
            fields[label] = int(literal.split("'b")[-1], 2)
            assert f".{signal}({signal})" in pins
        assert fields["en"] == 1 and fields["v6"] == 0
        ips.add(fields["addr"] & 0xFFFF_FFFF)
    assert len(ips) == 4
    return (
        "`undef FORMAL\n"
        + rtl.removesuffix("endmodule")
        + "always @* begin\n"
        + "\n".join(profile)
        + "\nend\n"
        + (HERE / "pending.svh").read_text()
    )


def guided(design):
    guide = (HERE / "guide.svh").read_text()
    constants = dict(re.findall(r"assume\((up\d_\w+) == ([0-9'b]+)\);", design))
    assert len(constants) == 12
    dynamic = set(re.findall(r"^assign (\w+) =", guide, re.MULTILINE))
    design = design.replace("(* anyconst *) reg [1:0] watch;", "wire [1:0] watch = 0;")
    header, body = design.removesuffix("endmodule\n").split(");", 1)
    ports = header.split("(", 1)[1].split(",")
    ties = [f"module {CLIENT}(input clk_net);"]
    for raw in ports:
        port = raw.strip()
        direction, declaration = port.split(maxsplit=1)
        name = declaration.split()[-1]
        if direction == "output" or name in dynamic:
            ties.append(f"wire {declaration};")
        elif name != "clk_net":
            value = constants.get(
                name, 4 if name == "poll_log2" else int(name.endswith("_ready"))
            )
            ties.append(f"wire {declaration} = {value};")
    return "`undef FORMAL\n" + "\n".join(ties) + body + guide


def simulate(work, design, label, cases):
    target = work / label
    target.mkdir()
    (target / "client.sv").write_text(design)
    with (target / "compile.log").open("w") as stream:
        subprocess.run(
            ["iverilog", "-g2012", "-s", "tb", "-o", "sim", "client.sv"],
            cwd=target,
            check=True,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    for index in cases:
        r = subprocess.run(
            ["vvp", "sim", f"+scenario={index}"],
            cwd=target,
            text=True,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        (target / f"case{index}.log").write_text(r.stdout)
        errors = re.findall(r"^ERROR: client.sv:(\d+):", r.stdout, re.MULTILINE)
        if label == "guided":
            assert "ERROR" not in r.stdout
            (event,) = re.findall(
                r"^(singleton|collision|rebase) (\d+)$", r.stdout, re.MULTILINE
            )
            assert event[0] == ("singleton", "collision", "rebase")[index]
            print("witness", *event, flush=True)
        else:
            assert errors and "assert(" in design.splitlines()[int(errors[0]) - 1]
            print(label, "rejected", flush=True)


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for profile, source in [("compact", compact), ("sfd", sfd)]:
        print(profile, hashlib.sha256(source.read_bytes()).hexdigest(), flush=True)
        design = model(source.read_text())
        BASE["check"](work, profile, design, CLIENT, 3, None, None)
        test = guided(design)
        simulate(work / profile, test, "guided", range(3))
        for label, old, new, case in (
            ("nonce", "m_org[ix] <= nonce;", "m_org[ix] <= ~nonce;", 0),
            ("ambiguous", "(hits & (hits - 4'h1)) == 4'h0", "1'b1", 1),
            ("early", "tx_mature & slot_bit", "tx_sampled & slot_bit", 2),
        ):
            assert test.count(old) == 1
            simulate(work / profile, test.replace(old, new), label, [case])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
