#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive only simulated MII pins and local clock commands on the compiled top."""

import csv
import io
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "delayed"))
from cases_mii import COOKIE, MODES, gen, signature
from measure import read_trace, wires


def feed(mode, cookies):
    out = io.StringIO()
    v6 = mode.endswith("6")
    src, dst = gen.LINK_LOCAL if v6 else (gen.REMOTE, gen.LOCAL)
    for i, cookie in enumerate(cookies):
        out.write("00\n" * 1500)
        header = gen.ntp.NtpPacket(
            vn=4 if i else 3,
            poll=6,
            precision=-24,
            xmit_ts=10000 + i,
            orig_ts=cookie,
            recv_ts=20000 + i if cookie else 0,
        ).build()
        body = header + signature(header, 1) if mode.startswith("signed") else header
        datagram = gen.udp.UdpDatagram(45000 + i, 123, body).build(src, dst)
        if v6:
            gen.send(
                out,
                gen.eth.ETHERTYPE_IPV6,
                gen.ipv6.IPv6Packet(src, dst, 17, datagram).build(),
            )
        else:
            gen.send(
                out,
                gen.eth.ETHERTYPE_IPV4,
                gen.ipv4.IPv4Packet(src, dst, 17, datagram).build(),
            )
    return out.getvalue()


def run(work, profile, mode, case, duration, gap, restore, cookies, after=0):
    directory = work / profile / f"{mode}-{case}"
    directory.mkdir()
    data = feed(mode, cookies)
    (directory / "mii.hex").write_text(data)
    command = [
        work / profile / "obj/Vcalendar_tb",
        "+pn=5",
        "+ps=15",
        "+li=0",
        "+ticks=3000000",
        f"+words={data.count(chr(10)) // 5}",
        f"+duration={duration}",
        f"+gap={gap}",
        f"+restore={restore}",
        f"+after={after}",
    ]
    with (directory / "trace.log").open("w") as log:
        subprocess.run(
            command, cwd=directory, check=True, stdout=log, stderr=subprocess.STDOUT
        )
    return read_trace(directory / "trace.log")


# Four low phases before SFD, and optionally one pause after SFD.
STOPS = {"short": (10, 0), "long": (40000, 0), "held": (10, 140000)}


def jobs():
    for pattern in STOPS:
        for gap in (1, 4):
            for restore in (0, 1):
                yield pattern, gap, restore


def series(work, profile, mode):
    control = run(work, profile, mode, "control", 0, 0, 0, [0] * 5)
    assert int(control["DEC"][0][3], 16) == COOKIE
    second = int(control["DEC"][1][3], 16)
    for pattern, gap, restore in jobs():
        duration, after = STOPS[pattern]
        run(
            work,
            profile,
            mode,
            f"{pattern}-{gap}-{restore}",
            duration,
            gap,
            restore,
            [0, 0, COOKIE, second, second],
            after,
        )


def validate_steps(events, pattern, gap, restore):
    count = 0 if not gap else 4 if pattern == "long" else 5
    assert list(map(int, events["RESULT"][0])) == [4 if gap else 0, count, count + 1]
    assert len(events.get("RESTORE", [])) == restore
    observed = [int(x[1]) for x in events["EPOCH"]]
    assert observed[0] == 1 and observed[-1] == count + 1
    if not gap:
        assert not any(events.get(k) for k in ("APPLY", "STEP", "PAUSE", "AFTER"))
        return
    duration, after = STOPS[pattern]
    pauses = events["PAUSE"]
    first = int(events["COMMIT"][0][0])
    cap = int(events["CAP"][0][0])
    assert len(pauses) == 4
    for i, (at, dt) in enumerate(pauses):
        assert first < int(at) < cap - duration and int(dt) == duration
        assert int(at) == int(pauses[0][0]) + i * (40 + duration)
    delta = 10000 * 0x2AF31DC461
    one = 1 << 64
    commands = [one, -one, one, -one]
    if pattern == "long":
        commands[-1] -= delta
    else:
        commands.append(-delta)
    for i, (expected, step, applied) in enumerate(
        zip(commands, events["STEP"], events["APPLY"], strict=True)
    ):
        assert int(step[1], 16) == int(applied[1], 16) == expected % (1 << 96)
        assert int(step[0]) + 10 == int(applied[0])
        if i < 4:
            assert first < int(step[0]) < cap - 10
            assert int(step[0]) == int(events["STEP"][0][0]) + i * gap * 10
        else:
            assert int(step[0]) == cap + 10
    second = int(events["END"][1][0])
    stamp = int(events["STAMP"][0][0])
    if after:
        ((at, dt),) = events["AFTER"]
        assert int(dt) == after and cap < int(at) < second < int(at) + after < stamp
    elif pattern == "short":
        assert cap < stamp < second
    else:
        assert second < cap
    assert (events.get("AFTER") is not None) == bool(after)
    if restore:
        assert (
            int(events["EPOCH"][-1][0])
            < int(events["RESTORE"][0][0])
            < int(events["DEC"][1][0])
        )


def validate_wire(raw, mode, i, alarm, origin, pair):
    v6 = mode.endswith("6")
    assert raw[12:14].hex() == ("86dd" if v6 else "0800")
    udp = raw[54 if v6 else 34 :]
    assert int.from_bytes(udp[2:4], "big") == 45000 + i
    pkt = udp[8:]
    signed = mode.startswith("signed")
    assert len(pkt) == (68 if signed else 48) and pkt[48:] == signature(
        pkt[:48], int(signed)
    )
    assert pkt[0] & 7 == 4 and (pkt[0] >> 3) & 7 == (4 if i else 3)
    assert (pkt[0] >> 6, pkt[1]) == ((3, 16) if alarm else (0, 2))
    assert int.from_bytes(pkt[24:32], "big") == origin
    assert pkt[32:48].hex() == pair[1] + pair[2]


def check(events, mode, pattern, gap, restore):
    validate_steps(events, pattern, gap, restore)
    frames = wires(events["WIRE"])
    assert [int(at) for at, muted in events["SLOT"] if muted == "0"] == list(frames)
    slots = [
        (int(at), int(muted))
        for at, muted in events["SLOT"]
        if int(at) not in frames or frames[int(at)][12:14] != b"\x08\x06"
    ]
    dec, xl, pairs, ends, commits, caps, returns = (
        events[k] for k in ("DEC", "XL", "PAIR", "END", "COMMIT", "CAP", "RET")
    )
    assert len(slots) == 5 and int(dec[0][3], 16) == COOKIE
    assert len({d[2] for d in dec}) == 1
    assert (dec[0][3] == dec[1][3]) == bool(gap)
    valid = {"long": "00111", "held": "10111"}.get(pattern, "11111")
    saved = (
        "00000" if gap and not restore else "00111" if pattern == "short" else "01111"
    )
    history = {3: 2} if restore else {}
    if restore and pattern == "held":
        history[2] = 0
    assert events.get("SAVE", []) == [
        [end[0], d[2], d[3]]
        for end, d, ok in zip(ends, dec, saved, strict=True)
        if ok == "1"
    ]
    assert len(events["STAMP"]) == valid.count("1")
    stamps = iter(events["STAMP"])
    for i, (d, x, pair, end, commit, cap, ret, slot) in enumerate(
        zip(dec, xl, pairs, ends, commits, caps, returns, slots, strict=True)
    ):
        at, muted = slot
        alarm = bool(gap and not restore and i)
        lookup = dec[0][3] if i == 2 else dec[2][3]
        origin = (20000 if i in history else 10000) + i
        assert int(d[1]) == 45000 + i and int(d[8]) == int(not alarm)
        assert int(d[9]) == int(i in history)
        assert x[0] == d[0] and int(x[2]) == (4 if i else 3)
        assert int(x[3], 16) == (int(lookup, 16) if gap and i >= 2 else 0)
        assert int(x[4], 16) == origin
        assert end[1] == saved[i] and int(end[2]) == int(pattern == "short" and i == 1)
        assert (
            int(d[0])
            < int(pair[0])
            < int(end[0])
            < int(commit[0])
            < at
            < int(cap[0])
            < int(ret[0])
        )
        assert d[3] == pair[1] and pair[1] != pair[2]
        if i in history:
            assert pair[2] == caps[history[i]][2] and int(returns[history[i]][0]) < int(
                d[0]
            )
        elif i:
            assert pair[2] not in {row[2] for row in caps[:i]}
        assert int(cap[1], 16) == (int(d[2]) << 64) | int(d[3], 16)
        assert commit[1] == cap[1] == ret[1]
        assert ret[2] == valid[i] and muted == int(valid[i] == "0")
        assert int(cap[4]) == muted
        if muted:
            assert at not in frames
            continue
        stamp = next(stamps)
        assert int(stamp[0]) > int(ret[0]) and int(stamp[1]) == 2048 + int(d[2])
        assert stamp[2] == d[3] + cap[2]
        validate_wire(frames[at], mode, i, alarm, origin, pair)
    return [
        mode,
        pattern,
        10 * gap,
        restore,
        slots[0][0],
        ends[1][0],
        returns[0][0],
        "".join(e[1] for e in events["EPOCH"]),
        valid,
        saved,
        "".join(d[9] for d in dec),
        int(2 in history),
    ]


def report(work):
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "mode",
            "pattern",
            "gap_ns",
            "forced_lock",
            "slot1_ns",
            "end2_ns",
            "return1_ns",
            "epochs",
            "tx_ok",
            "saved",
            "consumed",
            "old_t3",
        ]
    )
    for mode in MODES:
        for pattern, gap, restore in [("control", 0, 0), *jobs()]:
            case = "control" if not gap else f"{pattern}-{gap}-{restore}"
            compact, sfd = (
                read_trace(work / profile / f"{mode}-{case}" / "trace.log")
                for profile in ("compact", "sfd")
            )
            assert compact == sfd, (mode, case)
            out.writerow(check(compact, mode, pattern, gap, restore))


if __name__ == "__main__":
    import os
    from concurrent.futures import ThreadPoolExecutor

    if not __debug__:
        sys.exit("assertions required")
    os.umask(0o077)
    work = Path(sys.argv[1]).resolve()
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [
            pool.submit(series, work, p, m) for p in ("compact", "sfd") for m in MODES
        ]
        for f in futures:
            f.result()
    report(work)
