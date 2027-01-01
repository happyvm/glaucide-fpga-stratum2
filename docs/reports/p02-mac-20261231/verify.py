#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Tie the compact subproofs to the SFD build and audit every replay log."""

import csv
import hashlib
import re
import sys
from pathlib import Path

from packets import ABORT, POLL, UDP
from replay import inspect


def modules(path):
    data = path.read_bytes()
    print(path.parent.name, hashlib.sha256(data).hexdigest())
    return dict(
        re.findall(
            r"^module (\w+)(.*?^endmodule)$", data.decode(), re.MULTILINE | re.DOTALL
        )
    )


def compare(compact, sfd):
    original = modules(compact)
    instrumented = modules(sfd)
    units = ["mii_tx", "txhdl_chan"] + [
        "core_" + n
        for n in [
            "word_tx_cross",
            "eth_tx",
            "eth_tx_prefix",
            "eth_tx_bound",
            "eth_tx_fcs",
            "arb4",
            "arb6",
            "ipv4_tx",
            "ipv6_tx",
            "tx_arb",
            "tx_path",
            "tx_path_store",
            "tx_path_unpack",
            "stamp_tx_cross",
        ]
    ]
    for unit in units:
        module = "arty_top_" + unit
        text = instrumented[module]
        if unit in ("core_tx_path", "core_tx_path_store"):
            text = re.sub(
                r"^  (?:output (?:\[32:0\] )?|  \.)debug_sfd_(?:sample|toggle).*?\n",
                "",
                text,
                flags=re.MULTILINE,
            )
            text = re.sub(
                r"^  arty_debug_sfd_source debug_sfd_source \(.*?^  \);\n",
                "",
                text,
                flags=re.MULTILINE | re.DOTALL,
            )
        if text != original[module]:
            raise ValueError(module)
    print("matched modules excluding SFD observation", len(units))


def controls(logs):
    normal = (logs / "normal-0.log").read_text()
    trials = 0
    for kind in ("D", "T", "C", "E", "A4", "A6", "F"):
        lines = normal.splitlines()
        index = next(i for i, s in enumerate(lines) if s.startswith(kind + " "))
        parts = lines[index].split()
        if kind == "F":
            lines.pop(index)
        else:
            base = 16 if kind in ("D", "T", "C") else 10
            fmt = "x" if base == 16 else "d"
            parts[-1] = format(int(parts[-1], base) ^ 1, fmt)
            lines[index] = " ".join(parts)
        try:
            inspect("\n".join(lines), "normal", 0)
        except ValueError:
            trials += 1
        else:
            raise ValueError("missed " + kind)
    print("altered traces rejected", trials)


def verify(logs, summary):
    reference = (logs / "normal-0.log").read_text().splitlines()
    ids = [
        int(r.split()[2])
        for r in reference
        if r.startswith("E ") and int(r.split()[2]) not in ABORT
    ]
    times = [int(r.split()[2], 16) for r in reference if r.startswith("S ")]
    targets = {i: t + 86 for i, t in zip(ids, times, strict=True) if i in UDP - POLL}
    cases = ("normal", "classic", "expired", "restart", "tailreset")
    with summary.open() as stream:
        table = list(csv.reader(stream))[1:]
    if len(table) != 200:
        raise ValueError("incomplete replay")
    for idx, row in enumerate(table):
        case, phase = cases[idx % 5], idx // 5
        raw = (logs / f"{case}-{phase}.log").read_text()
        actual = inspect(raw, case, phase, targets if case == "classic" else None)
        if row != list(map(str, actual)):
            raise ValueError(row)
    for i in [2, 3, 4, 5, 6, 7]:
        print(
            ["grants", "commits", "rewinds", "expired", "complete", "stamps"][i - 2],
            sum(int(row[i]) for row in table),
        )
    print(
        "lead ns",
        min(int(row[-2]) for row in table),
        max(int(row[-1]) for row in table),
    )
    controls(logs)


if __name__ == "__main__":
    rtl, debug, logs, summary = map(Path, sys.argv[1:])
    compare(rtl, debug)
    verify(logs, summary)
