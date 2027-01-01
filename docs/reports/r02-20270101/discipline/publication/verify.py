#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate actual admission and status edges with the output frames on each top."""

import csv
import runpy
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
E = HERE.parents[1] / "entrelacement"
prior = runpy.run_path(str(E / "bursts" / "verify.py"))
MODES = prior["MODES"]
PHASES = ((5, 15), (5, 5), (0, 10), (7, 18), (9, 35))
LEADS = (0, 250, 450, 700)
BAD = (1000 << 32) + 1


def simulate(work, profile, mode, arguments, data, token):
    dest = work / profile / ("-".join([mode, *map(str, arguments), str(token)]))
    dest.mkdir()
    (dest / "mii.hex").write_text(data)
    words, left = divmod(data.count("\n"), 6)
    assert not left and words <= 2048
    args = [work / profile / "obj/Vcalendar_tb", "+li=0", "+ticks=0", f"+words={words}"]
    for key, value in zip(
        ("pn", "ps", "sgn", "lead", "recur", "sparse", "lag"), arguments, strict=True
    ):
        args.append(f"+{key}={value}")
    with (dest / "trace.log").open("w") as log:
        subprocess.run(
            args, cwd=dest, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=30
        )
    return prior["read_trace"](dest / "trace.log")


def check(events, mode, arguments, token):
    _pn, _ps, sgn, lead, recur, sparse, lag = arguments
    assert events["RESULT"] == [list(map(str, arguments))]
    pops, servo, sync, net, decisions, ends, pairs, stamps = (
        events[key]
        for key in ("POP", "SERVO", "SYNC", "NET", "DEC", "END", "PAIR", "STAMP")
    )
    # Five valid acquisitions. The signs of the two PANIC events, if both
    # are present, must differ. All T4s advance in the unchanged epoch.
    panic = -BAD if sgn else BAD
    offsets = [0] * 5 + [panic, 0] + ([-panic, 0] if recur else []) + [0]
    assert len(pops) == len(offsets)
    previous = 0
    for i, ((_, th, t4, *flags), off) in enumerate(zip(pops, offsets, strict=True)):
        assert int(th, 16) == off % (1 << 64) and int(t4, 16) > previous
        previous = int(t4, 16)
        assert list(map(int, flags)) == [
            1,
            int(off != 0),
            int(i > 5 and off == 0),
            int(off == 0),
        ]
    changes = ["3100", "4100"] + ["5010", "5011"] * (1 + recur) + ["4100"]
    assert ["".join(row[1:]) for row in servo] == changes
    assert [int(r[0]) for r in servo] == [int(r[0]) + 40 for r in [pops[0], *pops[4:]]]
    for path in (sync, net):
        assert [row[1:] for row in path] == [["1", "2"], ["0", "16"], ["1", "2"]]
    lost, restored = int(net[1][0]), int(net[2][0])
    fault, recover = int(pops[5][0]), int(pops[-1][0])
    assert [int(sync[1][0]), int(sync[2][0])] == [fault + 160, recover + 160]
    assert 160 < lost - fault <= 660 and 160 < restored - recover <= 660
    assert lost < int(pops[6][0]) < recover
    frames = prior["wires"](events["WIRE"])
    assert [int(t) for t, m in events["SLOT"] if m == "0"] == list(frames)
    assert all(m == "0" for _, m in events["SLOT"])
    packets = [
        (time, frame) for time, frame in frames.items() if frame[12:14] != b"\x08\x06"
    ]
    indices = [0, 1, 5] if sparse else list(range(6))
    states = []
    saves = []
    for i, d, end, pair, stamp, (at, frame) in zip(
        indices, decisions, ends, pairs, stamps, packets, strict=True
    ):
        t = int(d[0])
        ok = int(t < lost or t >= restored)
        expected = [0, 2] if ok else [3, 16]
        assert list(map(int, d[1:5])) == [45000 + i, ok, *expected]
        assert t < int(pair[0]) < int(end[0]) < at < int(stamp[0])
        assert end[1] == "0"
        assert stamp[1][:16] == pair[1] and int(stamp[1][16:], 16)
        assert pair[1] != pair[2]
        saved = int(end[2])
        assert saved == int(
            i != 0 and ok and (int(end[0]) < lost or int(end[0]) >= restored)
        )
        states.append(str(ok))
        saves.append(str(saved))
        hit = int(d[5])
        expected_hit = bool(i == 5 and token and sparse and saves[1] == "1")
        assert hit == int(expected_hit)
        if hit:
            assert pair[2] == stamps[1][1][16:] and int(stamps[1][0]) < t
        prior["validate_wire"](
            frame, mode, i, not ok, (20000 if hit else 10000) + i, pair
        )
    assert int(decisions[0][0]) < fault and int(decisions[-1][0]) >= restored
    if not sparse:
        assert states[2:4] == ["0", "0"] and states[4] == str(1 - recur)
        assert int(decisions[2][0]) < int(pops[6][0]) < int(decisions[3][0])
    ref = int(pairs[1][1], 16)
    if token:
        assert ref == token
    dec1 = int(decisions[1][0])
    if not lag:
        assert int(events["META"][1][0]) < fault < lost < packets[1][0]
        if lead == 0:
            assert dec1 < fault
        else:
            assert dec1 > fault
    else:
        assert int(stamps[1][0]) < fault
    return (
        lost - fault,
        restored - recover,
        dec1 - fault,
        dec1 - lost,
        int(ends[1][0]) - lost,
        packets[1][0] - lost,
        states[1],
        saves[1],
        decisions[-1][5],
        ref,
    )


def one(work, item):
    mode, pn, ps, sgn, lead, recur, sparse, lag, token = item
    data = prior["feed"](mode, [0] * 5 + [token])
    args = (pn, ps, sgn, lead, recur, sparse, lag)
    compact, sfd = (
        simulate(work, profile, mode, args, data, token)
        for profile in ("compact", "sfd")
    )
    assert compact == sfd, item
    try:
        return check(compact, mode, args, token)
    except AssertionError as e:
        raise AssertionError(item) from e


def main(work, dest):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    dest.mkdir()
    cases = [
        (mode, pn, ps, sgn, lead, recur, 0, 0, 0)
        for mode, (pn, ps), lead, sgn, recur in product(
            MODES, PHASES, LEADS, (0, 1), (0, 1)
        )
    ]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = dict(zip(cases, pool.map(lambda c: one(work, c), cases), strict=True))
    with (dest / "sweep.csv").open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "mode",
                "pn",
                "ps",
                "lead_ns",
                "drop_ns",
                "return_ns",
                "return_recur_ns",
                "dec_minus_fault_ns",
                "dec_minus_drop_ns",
                "end_minus_drop_ns",
                "sfd_minus_drop_ns",
                "valid2",
                "saved2",
            ]
        )
        for mode, (pn, ps), lead in product(MODES, PHASES, LEADS):
            rows = [
                results[mode, pn, ps, sgn, lead, recur, 0, 0, 0]
                for sgn, recur in product((0, 1), (0, 1))
            ]
            a, b, c, d = rows
            assert a == c and b == d and (a[0], a[2:]) == (b[0], b[2:])
            writer.writerow([mode, pn, ps, lead, a[0], a[1], b[1], *a[2:8]])
    cases = [
        (mode, 5, 15, 0, 0, 0, sparse, lag, results[mode, 5, 15, 0, 0, 0, 0, 0, 0][-1])
        for mode, sparse, lag in product(MODES, (0, 1), (0, 20000))
    ]
    # Use distinct work paths for the cache checks.
    with (dest / "history.csv").open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["mode", "sparse", "lag_ns", "saved2", "used2"])
        for case in cases:
            row = one(work, case)
            writer.writerow([case[0], *case[6:8], *row[7:9]])


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
