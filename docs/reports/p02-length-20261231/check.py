#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the NTP length contract on a split top and replay joined simulations."""

import argparse
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

from model import HERE, build, core, extract, only
from sim import simulate


def prove(work, model, fault=None):
    work.mkdir(parents=True)
    # The memories are cut in proof. Dropping their initialization loops
    # here avoids expanding thousands of unused rows in the frontend.
    model = re.sub(r"^  initial for .*?;$", "", model, flags=re.MULTILINE)
    model = re.sub(
        r"^  initial begin.*?^  end$", "", model, flags=re.MULTILINE | re.DOTALL
    )
    if fault:
        old, new = fault
        if model.count(old) != 1:
            raise ValueError(f"not a unique mutation site: {old}")
        model = model.replace(old, new)
    (work / "model.sv").write_text(model)
    with (work / "log").open("w") as stream:
        subprocess.run(
            ["yosys", "-s", HERE / "proof.ys"],
            cwd=work,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=210,
        )
    log = (work / "log").read_text()
    verdicts = re.findall(r"SAT proof finished - .*?(SUCCESS|FAIL)!", log)
    if verdicts != ["SUCCESS", "FAIL" if fault else "SUCCESS"] or ("Warning:" in log):
        raise ValueError((work / "log", verdicts))
    print(
        work.name,
        "detected" if fault else "PASS base and induction, 109 checks",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise ValueError("Run without python -O")
    os.umask(0o077)
    work = args.work
    work.mkdir(parents=True)
    data = args.top.read_bytes()
    source = data.decode()
    signed = only(r"assign signed_w = \(1'h([01]) & signed_rw\);", source) == "1"
    print("sha256", hashlib.sha256(data).hexdigest(), flush=True)
    model = build(source)
    prove(work / "joined", model)
    print("simulation PASS", simulate(model, work / "sim", signed), flush=True)
    if args.controls:
        for name, old, new in [
            (
                "end-early",
                "assign o_last = (k == (length - 7'h4));",
                "assign o_last = (k == (length - 7'h8));",
            ),
            (
                "poll-short",
                "assign p_last = (k == (length - 7'h4));",
                "assign p_last = (k == (length - 7'h8));",
            ),
            (
                "drop-abort",
                "assign abort = (o_last & (abort_reply | tx_guard));",
                "assign abort = 1'b0;",
            ),
            (
                "route-word",
                "assign pay6_data = reply_data;",
                "assign pay6_data = reply_data ^ 38'h40;",
            ),
            ("fifo-order", "head <= tail_v ? tail : tx_data;", "head <= tx_data;"),
        ]:
            prove(work / name, model, (old, new))
    # Local proof on the same UDP modules retains their payload memories.
    for family in "46":
        unit = core + "_udp" + family + "_tx"
        rtl = extract(source, unit)
        if (
            rtl not in source
            or rtl.split("\n);", 1)[1].split("endmodule")[0] not in model
        ):
            raise ValueError(unit)
    subprocess.run(
        [sys.executable, HERE.parent / "retry-20261231/udp.py", args.top, work / "udp"],
        check=True,
        timeout=600,
    )
    for family in "46":
        log = (work / "udp" / (family + "prove") / "log").read_text()
        if "successful proof by k-induction." not in log:
            raise ValueError(family)


if __name__ == "__main__":
    main()
