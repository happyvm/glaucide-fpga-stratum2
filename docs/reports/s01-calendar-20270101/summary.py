#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the proof artifacts and compose the two guard windows in ns."""

import csv
import sys
from hashlib import sha256
from pathlib import Path

import prove


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for name, text in (("compact", a), ("sfd", b)):
        prove.wiring(text)
        print(name, sha256(text.encode()).hexdigest())
    assert prove.unit(a, "arty_top_core_sync_engine_leap_apply") == prove.unit(
        b, "arty_top_core_sync_engine_leap_apply"
    )
    total = hits = negative = 0
    for name, build, n, h, m in [
        ("clock", lambda t: prove.local(t, "arty_top_core_clock", "clock"), 4, 2, True),
        (
            "state",
            lambda t: prove.local(t, "arty_top_core_sync_engine_state", "state"),
            8,
            3,
            True,
        ),
        ("status", prove.status, 1, 3, True),
        (
            "server",
            lambda t: prove.local(t, "arty_top_core_server", "server"),
            3,
            0,
            False,
        ),
        (
            "server_sfd",
            lambda t: prove.local(t, "arty_top_core_server", "server"),
            3,
            0,
            False,
        ),
        ("command", prove.command, 3, 2, False),
        ("network", lambda t: prove.timing(t, True), 3, 2, False),
        ("sync", lambda t: prove.timing(t, False), 3, 2, False),
    ]:
        model = build(b if name == "server_sfd" else a)
        if not name.startswith("server"):
            assert model == build(b)
        path = work / name
        assert (path / "store.sv").read_text() == model
        passed = (path / "test/PASS").read_text()
        if "abc pdr" in passed:
            assert "returned PASS" in passed
            assert (
                model.split("// SPDX-License-Identifier: Apache-2.0")[-1].count(
                    "assert ("
                )
                == n
            )
        else:
            assert "successful proof by k-induction" in passed
            assert (path / "test/model/design_smt2.smt2").read_text().count(
                "; yosys-smt2-assert "
            ) == n
        if h:
            cover = work / (name + "_cover")
            assert (cover / "store.sv").read_text() == model
            assert (cover / "test/PASS").read_text().count(
                "reached cover statement"
            ) == h
        if m:
            assert (
                "failed assertion" in (work / (name + "_bad") / "test/FAIL").read_text()
            )
        print(name, "PASS", n, "assertions", h, "covers", int(m), "rejected")
        total += n
        hits += h
        negative += int(m)
    leap = work / "deadline"
    assert (leap / "unit.v").read_text().strip() == prove.unit(
        a, "arty_top_core_sync_engine_leap_apply"
    )
    assert (
        "successful proof by k-induction" in (leap / "deadline_prove/PASS").read_text()
    )
    assert (leap / "deadline_prove/model/design_smt2.smt2").read_text().count(
        "; yosys-smt2-assert "
    ) == 12
    assert (leap / "deadline_cover/PASS").read_text().count(
        "reached cover statement"
    ) == 7
    print("leap_apply PASS 12 assertions 7 covers")
    print("total", total + 12, "assertions", hits + 7, "covers", negative, "rejected")
    assert 0x2AF89D2459 * 10**8 * 10**6 < (1 << 64) * 1000501
    window = 10**15 // (64 * 1000501)
    # First SYS edge inside the last 1/64 s, then one full sampling period.
    to_sync = 10 + max(21 * 10, 18 * 10) + 40
    to_net = to_sync + 12 * 40 + 20
    assert to_net <= 800 <= 96 * 40
    after = 31 * 40 - 90 - max(11 * 10, 10 * 10) - 20
    assert after == 1020
    print(
        "minimum window ns", window, "through guard ns", to_net, "retained ns", 96 * 40
    )
    print(
        "available before boundary ns",
        window - 96 * 40,
        "minimum hold after epoch ns",
        after,
    )
    with (work / "measure.csv").open() as source:
        rows = list(csv.DictReader(source))
    assert (
        len(rows)
        == len(
            {(r["li"], r["net_phase"], r["sync_phase"], r["advance_sys"]) for r in rows}
        )
        == 36
    )
    for li in ("1", "2"):
        selected = [r for r in rows if r["li"] == li]
        assert len(selected) == 18
        print("LI", li, len(selected), "cases per profile")
        for key in list(rows[0])[4:]:
            values = [int(row[key]) for row in selected]
            print(key, min(values), max(values))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
