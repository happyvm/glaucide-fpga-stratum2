#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check MII requests, launch timestamps and delayed completion across a real step."""

import csv
import io
import runpy
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parents[1] / "publication/verify.py"))["prior"]
gen, signature = prior["gen"], prior["signature"]


def feed(mode, cookies):
    out = io.StringIO()
    v6 = mode.endswith("6")
    source, dst = gen.LINK_LOCAL if v6 else (gen.REMOTE, gen.LOCAL)
    for i, cookie in enumerate(cookies):
        # Keep the pre-step cache row intact during the alarm.
        src = source[:-1] + bytes([source[-1] + 1]) if i in (1, 2) else source
        out.write("00\n" * 1500)
        header = gen.ntp.NtpPacket(
            vn=4,
            poll=6,
            precision=-24,
            xmit_ts=10000 + i,
            orig_ts=cookie,
            recv_ts=20000 + i if cookie else 0,
        ).build()
        body = (
            header + signature(header, 2 if i in (1, 2) else 1)
            if mode.startswith("signed")
            else header
        )
        datagram = gen.udp.UdpDatagram(45000 + i, 123, body).build(src, dst)
        ethertype, packet = (
            (gen.eth.ETHERTYPE_IPV6, gen.ipv6.IPv6Packet)
            if v6
            else (gen.eth.ETHERTYPE_IPV4, gen.ipv4.IPv4Packet)
        )
        gen.send(out, ethertype, packet(src, dst, 17, datagram).build())
    return out.getvalue()


def run(
    work,
    profile,
    mode,
    case,
    launch=3000,
    hold=0,
    rewind=5,
    pn=5,
    ps=15,
    idx=35,
    cookies=(0,) * 6,
):
    root = work / profile
    dest = root / f"{mode}-{case}-{rewind}-{pn}-{ps}"
    dest.mkdir(exist_ok=True)
    data = feed(mode, cookies)
    (dest / "mii.hex").write_text(data)
    words, left = divmod(data.count("\n"), 6)
    assert not left and words <= 2048
    args = [
        root / "obj/Vcalendar_tb",
        "+li=0",
        "+ticks=0",
        f"+words={words}",
        f"+pn={pn}",
        f"+ps={ps}",
        f"+rewind={rewind}",
        f"+index={idx}",
        f"+hold={hold}",
        f"+launch={launch}",
    ]
    with (dest / "trace.log").open("w") as log:
        subprocess.run(
            args, cwd=dest, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=90
        )
    return prior["read_trace"](dest / "trace.log")


# Relative launch delays at the reference PLL phase in ns. Offset each probe
# from a named boundary, and assert the resulting causal order in check().
# Values refer to DEC, END, COMMIT and SYS capture.
TIMING = {
    "plain4": (8780, 9040, 9860, 10770),
    "plain6": (10400, 10660, 11580, 12490),
    "signed4": (12800, 15560, 16480, 17370),
    "signed6": (14420, 17180, 18200, 19090),
}


def cases(mode):
    dec, end, commit, cap = TIMING[mode]
    step, change = 34770, 34900
    t3 = dec + 240
    last = step - cap
    yield "control", 3000, 0, 5, 15
    yield "rx", 32000, 0, 5, 15
    yield "validation", change - dec + 1000, 0, 5, 15
    at_dec = (change - dec) // 40 * 40
    yield "decision", at_dec, 0, 5, 15
    yield "opened", at_dec - 120, 0, 5, 15
    yield "at_t3", at_dec - 240, 0, 5, 15
    yield "frozen", at_dec - 280, 0, 5, 15
    if mode.startswith("signed"):
        yield "trailer", change - t3 - 1200, 0, 5, 15
    yield "end", step - end - 400, 0, 5, 15
    yield "commit", step - commit - 400, 0, 5, 15
    yield "next_sfd", last + 40, 0, 5, 15
    yield "cross_capture", last, 0, 5, 35
    yield "same_edge", last, 0, 5, 15
    yield "previous_sfd", last - 40, 0, 5, 15
    yield "delayed_alarm", 3000, 2, 64, 15
    yield "delayed_synced", 3000, 1, 720, 15


def cookies_from(trace):
    rx = {int(row[1]) - 45000: int(row[2], 16) for row in trace["META"]}
    return [0, 0, 0, rx[0], rx[3], rx[4]]


def launch_all(work, profiles):
    def one(case, cookies=(0,) * 6):
        profile, mode, (name, delay, hold, rewind, ps) = case
        return run(
            work, profile, mode, name, delay, hold, rewind, ps=ps, cookies=cookies
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        # Learn T2 in a first independent simulation, then request the
        # corresponding interleaved replies, even on the control probes.
        pilots = [
            (p, m, ("pilot", 3000, 0, r, ps))
            for p, m in product(profiles, TIMING)
            for r, ps in [(5, 15), (5, 35), (64, 15), (720, 15)]
        ]
        known = {
            (p, m, r, ps): cookies_from(trace)
            for (p, m, (_, _, _, r, ps)), trace in zip(
                pilots, pool.map(one, pilots), strict=True
            )
        }
        jobs = [(p, m, case) for p, m in product(profiles, TIMING) for case in cases(m)]
        seeds = [known[p, m, r, ps] for p, m, (_, _, _, r, ps) in jobs]
        for (p, m, (name, _, _, _, _)), cookies, trace in zip(
            jobs, seeds, pool.map(one, jobs, seeds), strict=True
        ):
            assert cookies_from(trace) == cookies, (
                p,
                m,
                name,
                cookies_from(trace),
                cookies,
            )


def calendar(t, case):
    _, delay, hold, rewind, ps = case
    idx = 35
    last = idx + (72 if rewind >= 512 else 21)
    assert t["RESULT"] == [list(map(str, (5, ps, rewind, delay, hold, 1, last + 33)))]
    for j, row in zip(range(-32, last + 1), t["INPUT"], strict=True):
        n, _at, t4, latency, epoch, offset = map(str, row)
        assert int(n) == j and int(epoch) == int(j > idx)
        assert int(offset) == ((-rewind << 32) % (1 << 64) if 0 <= j <= idx else 0)
        origin = (3_969_999_488 - (rewind if j > idx else 0)) << 64
        expected = origin + ((1 << 64) // 100_000_000) * (j + 32) * 1_600_000_000
        assert int(t4, 16) == expected >> 32, (j, t4, hex(expected >> 32))
        if j >= 42:
            rank = ((j - 42) // 4 + 8 - 2 * (j % 4)) % 8
            d = ((10 + rank) << 32) // 2000
        else:
            d = ((5 + j % 4) << 32) // 1000
        assert int(latency, 16) == d
    base = int(t["INPUT"][idx + 32][1])
    (cmd,), (step,), (apply,), (epoch,), (change,) = (
        t[k] for k in ("COMMAND", "STEP", "APPLY", "EPOCH", "CHANGE")
    )
    assert cmd[1] == epoch[1] == str(idx) and epoch[2] == change[1] == "1"
    assert cmd[2] == step[1] == apply[1] and int(step[1], 16) == (-rewind << 64) % (
        1 << 96
    )
    assert int(cmd[0]) == base + 34680 and int(step[0]) == base + 34770
    step = int(step[0])
    assert step + 10 == int(apply[0]) < int(change[0]) < int(epoch[0])
    assert int(change[0]) == step + 130
    recovery = 85 if rewind == 720 else 50
    for name in ("SYNC", "NET"):
        assert [x[1:] for x in t[name]] == [
            ["1", "2", "-18"],
            ["0", "16", "4"],
            ["1", "2", str(recovery)],
        ]
        assert int(t[name][1][0]) < int(cmd[0]) < int(t[name][2][0])
    return step, int(change[0]), recovery


def validate_frame(frame, mode, i, pair):
    v6 = mode.endswith("6")
    assert frame[12:14].hex() == ("86dd" if v6 else "0800")
    ip = frame[14:]
    assert ip[6 if v6 else 9] == 17
    udp = frame[54 if v6 else 34 :]
    assert (
        int.from_bytes(udp[:2], "big") == 123
        and int.from_bytes(udp[2:4], "big") == 45000 + i
    )
    assert int.from_bytes(udp[4:6], "big") == len(udp)
    addresses = ip[8:40] if v6 else ip[12:20]
    pseudo = addresses + len(udp).to_bytes(2, "big") + b"\0\x11"
    datagram = pseudo + udp
    assert int.from_bytes(udp[6:8], "big")
    assert (
        sum(
            int.from_bytes(datagram[k : k + 2], "big")
            for k in range(0, len(datagram), 2)
        )
        % 65535
        == 0
    )
    ntp = udp[8:]
    alarm = i in (1, 2)
    assert ntp[:2] == (b"\xe4\x10" if alarm else b"\x24\x02")
    assert int.from_bytes(ntp[24:32], "big") == i + (20000 if i >= 4 else 10000)
    assert ntp[32:48].hex() == pair[1] + pair[2]
    key = (2 if alarm else 1) if mode.startswith("signed") else 0
    assert ntp[48:] == signature(ntp[:48], key)


def check(t, mode, case):
    name, delay, hold, rewind, ps = case
    step, change, recovery = calendar(t, case)
    # This gate predicts the outcome from the stimulus before inspecting the RTL.
    on_edge = mode in ("plain4", "signed6")
    outcome = {
        "rx": "stale_rx",
        "validation": "stale_dec",
        "decision": "stale_dec" if on_edge else "cancel",
        "opened": "abort",
        "at_t3": "abort" if on_edge else "cut",
        "frozen": "cut",
        "trailer": "cut",
        "end": "cut",
        "commit": "cut",
        "next_sfd": "cut",
        "cross_capture": "cut",
        "delayed_synced": "muted",
    }.get(name, "frame")

    def index(label):
        rows = t.get(label, [])
        indexed = {int(r[1]) - 45000: r for r in rows}
        assert len(rows) == len(indexed)
        return indexed

    meta, lookup, dec, opened, t3, end = (
        index(k) for k in ("META", "XL", "DEC", "OPEN", "T3", "END")
    )
    all_ids = set(range(6))
    assert meta.keys() == lookup.keys() == all_ids
    assert dec.keys() == (all_ids - {1} if outcome.startswith("stale") else all_ids)
    assert index("CANCEL").keys() == ({1} if outcome == "cancel" else set())
    assert (
        opened.keys() == t3.keys() == end.keys() == dec.keys() - index("CANCEL").keys()
    )
    pair = dict(zip(sorted(t3), t["PAIR"], strict=True))
    ids = sorted(end.keys() - ({1} if outcome == "abort" else set()))
    commit, cap, ret = (
        dict(zip(ids, t[k], strict=True)) for k in ("COMMIT", "CAP", "RET")
    )
    frames = prior["wires"](t["WIRE"])
    slots = dict(
        zip(
            ids,
            [
                (int(at), int(muted))
                for at, muted in t["SLOT"]
                if int(at) not in frames or frames[int(at)][12:14] != b"\x08\x06"
            ],
            strict=True,
        )
    )
    cuts = t.get("CUT", [])
    assert len(cuts) == int(outcome == "cut")
    if cuts:
        at, stop, nibbles = map(int, cuts[0])
        assert at == slots[1][0] and nibbles == 18 and stop - at == 120
        assert int(cap[1][0]) > step
        # T3 was frozen in the old epoch. SYS already sees the new epoch.
        error = int(pair[1][2], 16) - int(cap[1][2], 16) - (rewind << 32)
        assert abs(error) < (1 << 32) // 1_000_000
    assert sorted(list(frames) + [int(x[0]) for x in cuts]) == [
        int(at) for at, m in t["SLOT"] if m == "0"
    ]
    cookies = cookies_from(t)
    assert t["SAVE"] == [[end[i][0], dec[i][2], dec[i][3]] for i in [0, 3, 4, 5]]
    # The alarm request must not overwrite the old context or its confirmed stamp.
    assert dec[0][2] == dec[3][2] == dec[4][2] == dec[5][2] != dec[2][2]
    assert lookup[3][5:9] == ["0", "1", "0", "1"]
    assert dec[3][4:8] == [meta[0][2], meta[0][2], "1", "1"]
    assert 0 < int(meta[3][2], 16) - cookies[3] < 2048 << 32
    # T2 of the two probes spans the actual backwards step, to within 101 us.
    delta = int(meta[2][2], 16) - int(meta[1][2], 16) + (rewind << 32)
    assert 0 < delta < ((101 << 32) // 1_000_000)
    assert int(meta[1][3]) == int(name == "rx")
    assert (int(meta[1][0]) > change) == (name == "rx")
    stamps = []
    for i in range(6):
        x = lookup[i]
        alarm = i in (1, 2)
        assert int(meta[i][0]) < int(x[0])
        assert int(x[2]) == int(int(x[0]) >= change)
        assert int(x[3], 16) == cookies[i]
        assert int(x[4], 16) == i + (20000 if i >= 4 else 10000)
        assert list(map(int, x[8:])) == [
            int(not alarm),
            int(i in dec),
            int(i not in dec),
            int(i >= 4),
        ]
        if i not in dec:
            assert int(x[0]) >= change
            continue
        d = dec[i]
        assert d[0] == x[0] and d[3] == meta[i][2]
        assert list(map(int, d[8:])) == [int(not alarm), int(i >= 4), 0]
        if i not in opened:
            assert int(d[0]) < change == int(index("CANCEL")[i][0])
            continue
        p = pair[i]
        assert p[0] == t3[i][0] and p[1] == d[3]
        assert int(d[0]) < int(opened[i][0]) < int(p[0]) < int(end[i][0])
        assert int(t3[i][2]) == int(end[i][2]) == int(i not in ids)
        assert int(end[i][3]) == int(not alarm)
        if i not in ids:
            assert int(opened[i][0]) < change <= int(p[0])
            continue
        if i >= 4:
            assert p[2] == cap[i - 1][2] and int(ret[i - 1][0]) < int(d[0])
        else:
            limit = 40 if slots[i][1] else 30
            assert 0 < int(p[2], 16) - int(p[1], 16) < ((limit << 32) // 1_000_000)
        at, muted = slots[i]
        assert int(end[i][0]) < int(commit[i][0]) < at < int(cap[i][0]) < int(ret[i][0])
        assert int(cap[i][0]) - at == 25
        assert commit[i][1] == cap[i][1] == ret[i][1]
        assert int(commit[i][1], 16) == (int(d[2]) << 64) | int(d[3], 16)
        assert muted == int((i == 1 and hold == 1) or (i == 2 and hold > 0))
        rejected = bool(muted or (i == 1 and cuts))
        assert int(cap[i][4]) == int(rejected) and int(ret[i][2]) == int(not rejected)
        if rejected:
            assert at not in frames
            continue
        validate_frame(frames[at], mode, i, p)
        if i < 4:
            assert abs(int(cap[i][2], 16) - int(p[2], 16)) < (1 << 32) // 1_000_000
        stamps.append((i, [str(2048 + int(d[2])), d[3] + cap[i][2]]))
    for (i, payload), stamp in zip(stamps, t["STAMP"], strict=True):
        assert stamp[1:] == payload and int(ret[i][0]) < int(stamp[0])
    if hold:
        ((pause,),), ((resume,),) = t["PAUSE"], t["RESUME"]
        h = hold - 1
        assert (
            int(pause)
            == int(cap[h][0])
            < step
            < int(end[2][0])
            < int(resume)
            < int(ret[h][0])
            < int(t["STAMP"][h][0])
        )
    else:
        assert not t.get("PAUSE") and not t.get("RESUME")
    if name == "at_t3":
        assert int(t3[1][0]) - change == (0 if on_edge else -20)
    if name == "frozen":
        assert int(t3[1][0]) < change < int(commit[1][0])
    if name == "trailer":
        assert int(t3[1][0]) < step < int(end[1][0])
    if name == "end":
        assert int(end[1][0]) < step < int(commit[1][0])
    if name == "commit":
        assert int(commit[1][0]) < step < slots[1][0]
    if name in ("next_sfd", "cross_capture", "same_edge", "previous_sfd"):
        assert (
            int(cap[1][0]) - step
            == {
                "next_sfd": 40,
                "cross_capture": 20,
                "same_edge": 0,
                "previous_sfd": -40,
            }[name]
        )
        assert int(ret[1][0]) > change
    if name == "control":
        assert int(ret[1][0]) < step

    def lag(table):
        return int(table[1][0]) - step if 1 in table else ""

    return [
        mode,
        name,
        rewind,
        ps,
        delay,
        outcome,
        recovery,
        lag(meta),
        lag(lookup),
        lag(t3),
        lag(end),
        lag(commit),
        slots[1][0] - step if 1 in slots else "",
        lag(cap),
        lag(ret),
        int(cuts[0][2]) if cuts else 0,
        int(ret[hold - 1][0]) - step if hold else "",
        meta[1][2],
        pair[1][2] if 1 in pair else "",
        meta[2][2],
        meta[3][2],
        pair[4][2],
        len(stamps),
    ]


def negative_control(trace, mode, case):
    """Make sure five independent trace corruptions fail the normal oracle."""
    fault = {
        "next_sfd": ("RET", 1, 2, "1"),
        "cross_capture": ("CUT", 0, 2, "20"),
        "same_edge": ("PAIR", 1, 2, trace["META"][2][2]),
        "delayed_synced": ("XL", 3, -1, "1"),
        "delayed_alarm": ("STAMP", 1, 2, "0" * 32),
    }.get(case[0])
    if fault is None:
        return
    label, row, field, value = fault
    bad = deepcopy(trace)
    bad[label][row][field] = value
    try:
        check(bad, mode, case)
    except AssertionError:
        return
    raise AssertionError((mode, case, "accepted corrupted trace", fault))


def report(work, profiles, output):
    rows = []
    for mode in TIMING:
        for case in cases(mode):
            name, _, _, rewind, ps = case
            traces = [
                prior["read_trace"](
                    work / p / f"{mode}-{name}-{rewind}-5-{ps}" / "trace.log"
                )
                for p in profiles
            ]
            try:
                assert all(t == traces[0] for t in traces)
                rows.append(check(traces[0], mode, case))
                negative_control(traces[0], mode, case)
            except AssertionError:
                print(mode, case, file=sys.stderr)
                raise
    with output.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "mode",
                "case",
                "rewind_s",
                "phase_sync_ns",
                "launch_ns",
                "outcome",
                "recovered_j",
                "meta_ns",
                "decision_ns",
                "t3_ns",
                "end_ns",
                "commit_ns",
                "slot_ns",
                "capture_ns",
                "retire_ns",
                "cut_nibbles",
                "delayed_retire_ns",
                "t2_probe",
                "t3_internal",
                "t2_after",
                "t2_recovered",
                "t3_interleaved",
                "complete_frames",
            ]
        )
        writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    work = Path(sys.argv[1])
    profiles = ("compact", "sfd")
    launch_all(work, profiles)
    report(work, profiles, work / "results.csv")
