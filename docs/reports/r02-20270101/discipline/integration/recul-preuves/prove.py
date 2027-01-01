#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the launch status, complete header, abort and saving across an epoch."""

import hashlib
import os
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[3]
E1 = HERE.parents[2] / "entrelacement"
P02 = REPORTS / "p02-cache-20261231"
cache = runpy.run_path(str(P02 / "prove.py"))
# Digest of the sorted Verilog modules in the two E1 reference inputs
# (r02-nd6-20270101/floor39), excluding the SYNC logic reverified in D1.
REFERENCE = {
    "compact": "8569ed1b4ba775a5bf1788586b2a88a4442e1c34db765cf0615efc459d1b8043",
    "sfd": "75daffbcbbafadffa1ae9777908ed429dd6208d33846e3cfac4010fe8f6f287f",
}


def check_top(top, name):
    text = top.read_bytes()
    modules = re.findall(
        rb"^module (\w+)(.*?^endmodule)$", text, re.MULTILINE | re.DOTALL
    )
    assert len(modules) == len(dict(modules)) == 104
    rest = dict(modules)
    for suffix in (b"", b"_filter", b"_fork", b"_selection", b"_servo", b"_state"):
        rest.pop(b"arty_top_core_sync_engine" + suffix)
    data = b"\n".join(b"module " + key + rest[key] for key in sorted(rest))
    assert hashlib.sha256(data).hexdigest() == REFERENCE[name]
    print(name, hashlib.sha256(text).hexdigest(), len(rest), "modules ND6")


def store(compact, sfd):
    # Check that the *only* differences in the store are the SFD observer
    # and its output ports, using the exact ND6 structural comparison.
    path = REPORTS / "r02-nd6-20270101/confirmed/formal"
    sys.path.insert(0, str(path))
    nd = runpy.run_path(str(path / "store.py"))
    raw = nd["original"](compact.read_text())
    assert raw == nd["remove_observer"](nd["original"](sfd.read_text()))
    print("common store", nd["digest"](raw))


def budgets():
    active = runpy.run_path(str(E1 / "active/budget.py"))
    ticks = dict(active["budget"]())
    print("active TX", ticks["total"], ticks["threshold"], ticks["margin"])
    service = active["service"]
    ack = sum(service[k] for k in ("REPLY", "BRIDGE", "WIRE", "RETURN"))
    assert ack == 9_613_820
    # Reuse E2's lower bound only under the two-majority hypothesis.
    renew = ((127 << 58) // 0x2AF89D2459 + 1) * 10 - 130
    assert renew == 1_983_383_180 and ack < renew
    print("continuous ns", ack, renew, renew - ack)


def model(top):
    unit, rtl = cache["server"](top.read_text(), set())
    freeze, _ = (E1 / "active/freeze.svh").read_text().split("// Witness ")
    words = (P02 / "words.svh").read_text()
    spec = freeze + words + (HERE / "flight.svh").read_text()
    return unit, cache["once"](rtl, "endmodule", spec + "\nendmodule")


def prove(folder, unit, rtl, depth, counts):
    cache["run"](folder, rtl, depth=depth, unit=unit)
    smt = (folder / "test/model/design_smt2.smt2").read_text()
    assert smt.count("; yosys-smt2-assert ") == counts[0]
    # Exclude the clock bookkeeping inserted by formalff, not an RTL premise.
    assumptions = re.findall(r"^; yosys-smt2-assume .*", smt, re.MULTILINE)
    assert sum("$auto$formalff." not in line for line in assumptions) == counts[1]
    print("assert", counts[0], "assume", counts[1], "depth", depth)


def admission(compact, sfd, work):
    for name, top in (("compact", compact), ("sfd", sfd)):
        unit, source = cache["server"](top.read_text(), set())
        guard = (HERE / "guard.svh").read_text()
        rtl = cache["once"](source, "endmodule", guard + "\nendmodule")
        prove(work / (name + "_guard"), unit, rtl, 2, (2, 0))


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(REPORTS.parents[1] / "out"):
        raise ValueError("use a private directory below out/ and enable assertions")
    check_top(compact, "compact")
    check_top(sfd, "sfd")
    store(compact, sfd)
    budgets()
    admission(compact, sfd, work)
    freeze = runpy.run_path(str(E1 / "active/freeze.py"))
    delayed = runpy.run_path(str(E1 / "delayed/prove.py"))
    for name, top in (("compact", compact), ("sfd", sfd)):
        unit, rtl = model(top)
        prove(work / name, unit, rtl, 3, (45, 0))
        cover = work / (name + "_cover")
        spec = (HERE / "witness.svh").read_text()
        guided = cache["once"](rtl, "endmodule", spec + "\nendmodule")
        cache["run"](cover, guided, "cover", 43, covers=5, unit=unit)
        if name == "compact":
            freeze["sensitivity"](cover, guided)
        prove(work / (name + "_late"), *delayed["model"](top), 5, (53, 1))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
