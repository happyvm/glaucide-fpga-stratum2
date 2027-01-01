#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check MII replies when the servo expires for exactly 80 clocks."""

import csv
import runpy
import sys
from itertools import product
from pathlib import Path

here = Path(__file__).resolve().parent
pub = runpy.run_path(str(here.parents[1] / "publication/verify.py"))
prior = pub["prior"]


def check(work, mode, pn, ps, lead):
    data = prior["feed"](mode, [0] * 6)
    args = (pn, ps, 0, lead, 0, 0, 0)
    a, b = (
        pub["simulate"](work, profile, mode, args, data, 0)
        for profile in ("compact", "sfd")
    )
    assert a == b
    assert a["RESULT"] == [list(map(str, args))]
    assert len(a["POP"]) == 5
    assert ["".join(r[1:]) for r in a["SERVO"]] == ["3100", "4100", "4000", "4100"]
    for key in ["SYNC", "NET"]:
        assert [r[1:] for r in a[key]] == [["1", "2"], ["0", "16"], ["1", "2"]]
    lost, restored = (int(r[0]) for r in a["NET"][1:])
    for key in ["SERVO", "SYNC"]:
        assert int(a[key][-1][0]) - int(a[key][-2][0]) == 3200
    assert lost < restored
    frames = prior["wires"](a["WIRE"])
    assert [int(t) for t, m in a["SLOT"] if m == "0"] == list(frames)
    packets = [(t, frame) for t, frame in frames.items() if frame[12:14] != b"\x08\x06"]
    assert len(packets) == 6
    for i, decision, pair, end, packet in zip(
        range(6), a["DEC"], a["PAIR"], a["END"], packets, strict=True
    ):
        t = int(decision[0])
        ok = int(t < lost or t >= restored)
        assert list(map(int, decision[1:])) == [
            45000 + i,
            ok,
            *([0, 2] if ok else [3, 16]),
            0,
        ]
        assert int(end[1]) == 0
        if not ok:
            assert i == 1 and int(end[2]) == 0
        assert t < int(pair[0]) < int(end[0]) < packet[0]
        prior["validate_wire"](packet[1], mode, i, not ok, 10000 + i, pair)
    return [
        mode,
        pn,
        ps,
        lead,
        restored - lost,
        int(a["DEC"][1][0]) - lost,
        packets[1][0] - restored,
        *a["DEC"][1][3:5],
    ]


def main(work, dest):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    rows = [
        check(work, mode, pn, ps, lead)
        for mode, (pn, ps), lead in product(pub["MODES"], pub["PHASES"], pub["LEADS"])
    ]
    assert {row[-1] for row in rows} == {"2", "16"}
    with dest.open("x") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "mode",
                "pn",
                "ps",
                "lead_ns",
                "low_net_ns",
                "decision_minus_loss_ns",
                "sfd_minus_return_ns",
                "li",
                "stratum",
            ]
        )
        writer.writerows(rows)
    print(len(rows), "pairs checked")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
