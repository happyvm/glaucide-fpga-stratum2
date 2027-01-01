#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the true step, holdover and the six responses on the MII pins."""

import csv
import runpy
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parents[1] / "publication/verify.py"))["prior"]
INCR = (1 << 64) // 100_000_000
# Start of frame relative to the 1 952 s sample. Aim for a decision
# about 1 us into the alarm in each format, including signed requests.
LEAD = {"plain4": 23200, "plain6": 21600, "signed4": 19200, "signed6": 17600}


def run(work, case, profile, ticks):
    mode, pn, ps, sign, bias, alignment = case
    exact = alignment >= 0
    launch = 25400 if exact else LEAD[mode]
    root = work / profile
    dest = root / "-".join(map(str, (*case, ticks)))
    dest.mkdir(exist_ok=True)
    data = prior["feed"](mode, [0] * 6)
    (dest / "mii.hex").write_text(data)
    words, left = divmod(data.count("\n"), 6)
    assert not left and words <= 2048
    args = [
        root / "obj/Vcalendar_tb",
        "+li=0",
        f"+ticks={ticks}",
        f"+words={words}",
        f"+pn={pn}",
        f"+ps={ps}",
        f"+sgn={sign}",
        f"+bias={bias}",
        f"+launch={launch}",
        f"+exact={int(exact)}",
        f"+align={max(0, alignment)}",
    ]
    with (dest / "trace.log").open("w") as log:
        subprocess.run(
            args, cwd=dest, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=90
        )
    return prior["read_trace"](dest / "trace.log")


def check(case, trace, precise, ticks, renewed=False, witness=False):
    # Latest replies allow confirmation one poll earlier. Keep the 512 s
    # expiry stimulus at its original index to compare identical traces.
    command = 37 if witness else 41
    resume = command + 15
    mode, pn, ps, sign, bias, alignment = case
    exact = alignment >= 0
    launch = 25400 if exact else LEAD[mode]
    assert trace["RESULT"] == [list(map(str, (pn, ps, sign, launch, bias, 1, 156)))]
    inputs = {int(r[0]): r for r in trace["INPUT"]}
    pops = {int(r[1]): r for r in trace["POP"]}
    assert len(inputs) == len(pops) == len(trace["POP"]) == 156
    for j in range(-32, 124):
        _, at, t4, delay, epoch, offset = inputs[j]
        assert int(epoch) == int(j > command)
        delta = (1 - 2 * sign) * (1 << 32)
        assert int(offset) == (delta % (1 << 64) if 0 <= j <= command else 0)
        # Exact nominal increments of the 96-bit accumulator since start,
        # including the signed command actually applied to it.
        origin = 3_969_999_488 << 64
        cycles = (j + 32) * 1_600_000_000 + bias + (ticks if j == 122 else 0)
        expected = origin + INCR * cycles + (delta << 32 if j > command else 0)
        if exact and j >= 122:
            expected += 512 * ((1 << 64) % 100_000_000)
        assert int(t4, 16) == expected >> 32, (case, j, t4, hex(expected >> 32))
        if 42 <= j < 122:
            rank = ((j - 42) // 4 + 8 - 2 * (j % 4)) % 8
            d = ((10 + rank) << 32) // 2000
        else:
            d = ((5 + j % 4) << 32) // 1000
        assert int(delay, 16) == d
        assert int(at) < int(pops[j][0]) < int(at) + 54000
    (cmd,), (applied,), (epoch,) = trace["COMMAND"], trace["APPLY"], trace["EPOCH"]
    assert cmd[1] == epoch[1] == str(command) and epoch[2] == "1"
    assert cmd[2] == applied[1] and int(cmd[2], 16) == (delta << 32) % (1 << 96)
    assert int(cmd[0]) - int(inputs[command][1]) == 34680
    sys_latency = int(applied[0]) - int(cmd[0])
    sync_latency = int(epoch[0]) - int(cmd[0])
    assert (sys_latency, sync_latency) == ((90, 320) if ps == 15 else (87, 280))
    for key in ["SYNC", "NET"]:
        assert [r[1:4] for r in trace[key][:3]] == [
            ["1", "2", "-18"],
            ["0", "16", "1"],
            ["1", "2", str(resume)],
        ]
        assert [r[1:4] for r in trace[key][3:]] in (
            [],
            [["0", "16", "122"], ["1", "2", "122"]],
        )
    assert int(trace["SYNC"][2][0]) - int(inputs[resume][1]) == (
        26760 if witness else 26720
    )
    # Derive x8 from the actual two correction instants independently
    # of the x8 trace, before and after the full 32.32 age correction.
    base = int(inputs[122][1])
    previous, current = [int(pops[j][2], 16) for j in (90, 122)]
    assert [j for j in range(90, 123) if pops[j][5] == "1"] == [90, 122]
    assert [int(pops[j][0]) - int(inputs[j][1]) for j in (90, 122)] == [33800, 33680]
    assert (current - previous >= (512 << 32)) == bool(ticks)
    excess = current - (previous if precise else (previous >> 16) << 16) - (512 << 32)

    # Bound the fractional bits below the observed Q32 timestamp.
    def width(ticks):
        return max(0, 1 + ticks // (4 * INCR)) * 40

    pulse = width(excess << 32)
    assert pulse == width(((excess + 1) << 32) - 1)
    if renewed:
        assert exact and pulse == 40 and pops[122][5] == "1"
        pulse = 0
    expiry = [r for r in trace["EXP"] if r[1] == "122"]
    assert [int(r[0]) - base for r in expiry] == (
        [33760 - pulse, 33760] if pulse else []
    )
    sync = [int(r[0]) - base for r in trace["SYNC"][3:]]
    assert sync == ([33880 - pulse, 33880] if pulse else [])
    net = [int(r[0]) - base for r in trace["NET"][3:]]
    if net:
        assert all(0 < n - s <= 500 for n, s in zip(net, sync, strict=True))
    else:
        assert pulse < 480
    frames = prior["wires"](trace["WIRE"])
    assert all(m == "0" for _, m in trace["SLOT"])
    assert [int(t) for t, _ in trace["SLOT"]] == list(frames)
    packets = [(t, f) for t, f in frames.items() if f[12:14] != b"\x08\x06"]
    for i, decision, pair, end, packet in zip(
        range(6), trace["DEC"], trace["PAIR"], trace["END"], packets, strict=True
    ):
        t = int(decision[0])
        ok = [r[1] for r in trace["NET"] if int(r[0]) <= t][-1] == "1"
        assert ok == (i != 1 and not (i == 4 and net and net[0] <= t - base < net[1]))
        assert list(map(int, decision[1:])) == [
            45000 + i,
            int(ok),
            *([0, 2] if ok else [3, 16]),
            0,
        ]
        assert t < int(pair[0]) < int(end[0]) < packet[0]
        assert int(end[1]) == 0
        if not ok:
            assert int(end[2]) == 0
        prior["validate_wire"](packet[1], mode, i, not ok, 10000 + i, pair)
    dec = trace["DEC"][4]
    if exact:
        assert current - previous == 512 << 32
        assert pulse == (0 if renewed else 40)
    elif precise and not ticks:
        assert pulse == 0 and not net and dec[3:5] == ["0", "2"]
    elif bias == 1:
        assert pulse == 3200 and net[1] - net[0] == 3120 and dec[3:5] == ["3", "16"]
        assert (packets[4][0] - base > net[1]) == mode.startswith("signed")
    return [
        *([alignment] if exact else []),
        mode,
        pn,
        ps,
        1 - 2 * sign,
        bias * 10,
        sys_latency,
        sync_latency,
        current - previous - (512 << 32),
        sync[0] if sync else "",
        pulse,
        net[0] if net else "",
        net[1] - net[0] if net else 0,
        int(dec[0]) - base,
        packets[4][0] - base,
        *dec[3:5],
    ]


def main(work, dest, mode, witness=False):
    precise = mode != "initial"
    ticks = {"initial": 0, "precise": 0, "late": 331, "exact": 12, "renew": 12}[mode]
    if not __debug__:
        raise RuntimeError("Enable assertions")
    cases = [
        (m, p, s, sign, 1, -1)
        for m, (p, s), sign in product(LEAD, [(5, 15), (7, 18)], range(2))
    ]
    if not ticks:
        cases += [
            ("plain4", 5, 15, 0, b, -1)
            for b in (100, 500, 1197, 1198, 1209, 1210, 1400)
        ]
    if mode in ("exact", "renew"):
        cases = [
            ("plain4", p, s, sign, 1, a)
            for (p, s), sign, a in product([(5, 15), (7, 18)], range(2), range(6))
        ]
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {
            (case, profile): pool.submit(run, work, case, profile, ticks)
            for case in cases
            for profile in ("compact", "sfd")
        }
        rows = []
        for case in cases:
            a, b = [jobs[case, p].result() for p in ("compact", "sfd")]
            assert a == b, case
            rows.append(check(case, a, precise, ticks, mode == "renew", witness))
    if mode == "exact":
        assert all(int(r[12]) == (240 if r[0] == 3 else 0) for r in rows)
        assert all(r[-1] == ("16" if r[0] == 3 else "2") for r in rows)
    if mode == "renew":
        assert all(r[-1] == "2" and r[12] == 0 for r in rows)
    with dest.open("x") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            (["extra_sync_cycles"] if mode in ("exact", "renew") else [])
            + [
                "mode",
                "pn",
                "ps",
                "sign",
                "bias_ns",
                "command_sys_ns",
                "epoch_sync_ns",
                "age_minus_512s_q32",
                "loss_sync_ns",
                "width_sync_ns",
                "loss_net_ns",
                "width_net_ns",
                "decision_ns",
                "sfd_ns",
                "li",
                "stratum",
            ]
        )
        writer.writerows(rows)
    print(len(rows), "pairs checked")


if __name__ == "__main__":
    mode = sys.argv[3] if len(sys.argv) > 3 else "initial"
    if mode not in ("initial", "precise", "late", "exact", "renew"):
        raise ValueError(mode)
    main(
        Path(sys.argv[1]).resolve(),
        Path(sys.argv[2]),
        mode,
        sys.argv[4:] == ["witness"],
    )
