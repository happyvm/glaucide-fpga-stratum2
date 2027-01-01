#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bind SBY results to both integrated designs, checking identical submodules."""

import hashlib
import re
import sys
from pathlib import Path

from prove import HERE, SPECS, base, model


def connected(top):
    base["wiring"](top)
    for name, pins in [
        ("client", ["time_rw(time_rw)", "samples_data(smp_tx_data)"]),
        ("sync", ["sy(synced)", "time_rw(slow_time)", "net_time(time_rw)"]),
        ("sync_engine", ["synced(s)"]),
        (
            "sync_engine_servo",
            ["synced(ssync)", "time_rw(time_rw)", "corrected_at(corrected)"],
        ),
        (
            "sync_engine_state",
            ["servo_synced(ssync)", "corrected_at(corrected)", "synced(synced)"],
        ),
        ("server", ["synced(synced)"]),
    ]:
        (block,) = re.findall(
            rf"^  arty_top_core_{name} \w+\(.*?^  \);",
            top,
            flags=re.MULTILINE | re.DOTALL,
        )
        assert all("." + p in block for p in pins), name


def verify(folder, key, rtl, covers, mutation):
    stage = folder / key
    assert (stage / "store.sv").read_text() == rtl, key
    assert "successful proof by k-induction" in (stage / "test/PASS").read_text()
    n = (
        (stage / "test/model/design_smt2.smt2")
        .read_text()
        .count("; yosys-smt2-assert ")
    )
    assert n > 0
    steps = []
    if covers:
        d = folder / (key + "_cover")
        guide = HERE / (key + "_guide.svh")
        checked = (
            rtl.removesuffix("endmodule\n") + guide.read_text()
            if guide.exists()
            else rtl
        )
        assert (d / "store.sv").read_text() == checked
        steps = sorted(
            map(
                int,
                re.findall(
                    r"reached cover statement .*? step (\d+)",
                    (d / "test/PASS").read_text(),
                ),
            )
        )
        assert len(steps) == covers[0]
    if mutation:
        d = folder / (key + "_bad")
        assert (d / "store.sv").read_text() == rtl.replace(*mutation)
        assert "failed assertion" in (d / "test/FAIL").read_text()
    print(
        folder.name,
        key,
        n,
        "assertions",
        len(steps),
        "covers",
        int(bool(mutation)),
        "rejected",
        steps,
    )
    return n, len(steps), int(bool(mutation))


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for profile, top in [("compact", a), ("sfd", b)]:
        connected(top)
        print(profile, hashlib.sha256(top.encode()).hexdigest(), "wiring PASS")
    total = [0, 0, 0]
    for key, (suffix, _, covers, mutation) in SPECS.items():
        name = "drain" if suffix == "drain" else "arty_top_core_" + suffix
        jobs = [("compact", model(a, key, name))]
        if key in {"admin", "client", "server"}:
            jobs.append(("sfd", model(b, key, name)))
        else:
            assert jobs[0][1] == model(b, key, name)
        for label, rtl in jobs:
            row = verify(work / label, key, rtl, covers, mutation)
            total = [x + y for x, y in zip(total, row, strict=True)]
    print("total", total[0], "assertions", total[1], "covers", total[2], "rejected")
    formal = work / "tagged" / "servo"
    servo = base["unit"](a, "arty_top_core_sync_engine_servo")
    assert (
        (work / "tagged" / "servo.v")
        .read_text()
        .startswith(servo.removesuffix("endmodule"))
    )
    assert "successful proof by k-induction" in (formal / "PASS").read_text()
    if "input [542:0] sel_data" in servo or "input [543:0] sel_data" in servo:
        assert "wire confirmed;" in servo and "reg requalify" in servo
        expected = 51
    else:
        assert "input [508:0] sel_data" in servo
        expected = 48
    assert (formal / "model/design_smt2.smt2").read_text().count(
        "; yosys-smt2-assert "
    ) == expected
    print(f"tagged {expected} assertions PASS")
    sat = (work / "panic.log").read_text()
    assert sat.splitlines() == [
        "response PASS",
        "panic rejected",
        "latency rejected",
        "stale rejected",
        "leap rejected",
        "level rejected",
        "5 synthetic snapshots PASS",
    ]
    print(sat, end="")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
