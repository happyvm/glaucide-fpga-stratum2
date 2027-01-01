#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Witnesses using synthetic application vectors on an unmodified server."""

import subprocess
import sys
from pathlib import Path

from prove import DATES, HERE, MATCH, WORDS, extract, once

sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "tx-admission-20261230/ndp")]
from ndp import KEY, replay


def simulate(top, work):
    work.mkdir(parents=True)
    original = extract(top.read_text(), "server")[1]
    for group, token in enumerate(["n4", "s4", "n6", "s6"]):
        with (work / f"req{group}.hex").open("w") as stream:
            for seq in range(15):
                prev = {3: 0, 4: 2, 5: 4, 6: 3, 7: 0}.get(seq)
                ask = (
                    0
                    if prev is None
                    else ((100 + group * 4) << 32) + (prev + 1) * 10000
                )
                data = (
                    bytes.fromhex("230006ec")
                    + bytes(20)
                    + ask.to_bytes(8, "big")
                    + (500 + seq).to_bytes(8, "big")
                    + (1000 + seq).to_bytes(8, "big")
                )
                body = (data + replay.signature(data, KEY[token])).ljust(68, b"\0")
                for i in range(0, 68, 4):
                    print(body[i : i + 4].hex(), file=stream)

    def execute(name, text):
        src = name + ".sv"
        (work / src).write_text(text)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-DFORMAL",
                "-s",
                "cache_tb",
                "-o",
                name,
                src,
                HERE / "cache_tb.sv",
            ],
            check=True,
            cwd=work,
        )
        result = subprocess.run(
            ["vvp", name],
            cwd=work,
            timeout=60,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        (work / (name + ".log")).write_text(result.stdout)
        return result

    result = execute("server", original)
    if (
        result.returncode
        or "ERROR:" in result.stdout
        or result.stdout.count("PASS ") != 4
    ):
        raise ValueError(work / "server.log")
    for line in result.stdout.splitlines():
        if line.startswith("PASS "):
            print(line)
    for name, before, after, property_name in [
        ("main", "xl_main_match <= main_match;", "xl_main_match <= old_match;", MATCH),
        (
            "secondary",
            "xl_old_match <= old_match;",
            "xl_old_match <= main_match;",
            MATCH,
        ),
        (
            "promotion",
            "xl_old_tx[xl_lookup_slot] <= xl_stamps_q[63:0];",
            "xl_old_tx[xl_lookup_slot] <= 0;",
            DATES,
        ),
        ("shift", "ra <= ra_n;", "ra <= ra_n ^ (128'd1 << 96);", WORDS),
        ("freeze", "m_t3 <= t3;", "m_t3 <= t3 ^ 1;", WORDS),
        (
            "rollover",
            "assign distinct_t3 = (at_or_before_rx ? replacement : t3p_w);",
            "assign distinct_t3 = (at_or_before_rx ? m_rxts + 64'd1 : t3p_w);",
            DATES,
        ),
    ]:
        mutant = once(original, before, after)
        (line,) = [
            n
            for n, s in enumerate(mutant.splitlines(), 1)
            if s.endswith("// " + property_name)
        ]
        result = execute(name, mutant)
        if f"ERROR: {name}.sv:{line}:" not in result.stdout:
            raise ValueError(work / (name + ".log"))
        print(name, "rejected")


if __name__ == "__main__":
    simulate(*map(Path, sys.argv[1:]))
