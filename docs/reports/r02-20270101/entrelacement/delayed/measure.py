#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate the three decisions with the two-way cache, TX completions and MII."""

import csv
import sys
from pathlib import Path
from zlib import crc32

from cases_mii import COOKIE, MODES, signature


def read_trace(path):
    events = {}
    for line in path.read_text().splitlines():
        if line.startswith("- "):
            continue
        label, *fields = line.split()
        events.setdefault(label, []).append(fields)
    assert len(events["RESULT"]) == 1, path
    return events


def wires(rows):
    packets = {}
    for at, text in rows:
        frame = bytes.fromhex(text)
        assert frame[:8] == bytes.fromhex("55" * 7 + "d5")
        assert int.from_bytes(frame[-4:], "little") == crc32(frame[8:-4])
        assert int(at) not in packets
        packets[int(at)] = frame[8:-4]
    return packets


def check(events, mode, held):
    control, applied, epoch, opened, count = map(int, events["RESULT"][0])
    assert control == int(not held) and count == 3
    dec, xl, pairs, ends, caps = (
        events[k] for k in ("DEC", "XL", "PAIR", "END", "CAP")
    )
    returns = [r for r in events["RET"] if int(r[1], 16)]
    frames = wires(events["WIRE"])
    assert [int(at) for at, muted in events["SLOT"] if muted == "0"] == list(frames)
    slots = [
        (int(at), int(muted))
        for at, muted in events["SLOT"]
        if int(at) not in frames or frames[int(at)][12:14] != b"\x08\x06"
    ]
    assert all(
        len(group) == 3 for group in (dec, xl, pairs, ends, caps, returns, slots)
    )
    assert int(dec[0][3], 16) == COOKIE
    assert len({d[2] for d in dec}) == 1
    assert len(events["STAMP"]) == (2 if held else 3)
    assert len(events["SAVE"]) == (1 if held else 3)
    if held:
        ((resume,),) = events["RESUME"]
        ((step, delta),) = events["STEP"]
        assert int(step) == applied and int(delta, 16) == (1 << 96) - (1 << 64)
        assert (
            int(caps[0][0]) < applied < epoch <= opened < int(dec[1][0]) < int(resume)
        )
        assert int(ends[1][0]) < int(events["STAMP"][0][0]) < int(dec[2][0])
        assert dec[0][3] == dec[1][3] and int(dec[1][0]) - int(dec[0][0]) == 10**9
        assert dec[1][4:9] == [dec[0][3], dec[0][3], "1", "0", "0"]
        assert dec[2][5] == dec[0][3] and xl[2][3:] == ["0", "1", "0", "0"]
        assert int(pairs[2][2], 16) != int(caps[0][2], 16)
        assert len(events["MUTE"]) == 1 and events["MUTE"][0][1] == caps[1][1]
    else:
        assert not (
            applied
            or epoch
            or opened
            or events.get("MUTE")
            or events.get("RESUME")
            or events.get("STEP")
        )
        assert pairs[1][2] == caps[0][2] and pairs[2][2] != caps[0][2]
        assert int(events["STAMP"][0][0]) < int(dec[1][0])

    stamps = iter(events["STAMP"])
    for i, (d, x, pair, end, cap, ret, slot) in enumerate(
        zip(dec, xl, pairs, ends, caps, returns, slots, strict=True)
    ):
        used = not held and i == 1
        alarm = held and i > 0
        silent = held and i == 1
        at, muted = slot
        assert (
            int(d[1]) == 45000 + i
            and int(d[9]) == int(used)
            and int(d[8]) == int(not alarm)
        )
        assert x[0] == d[0] and int(x[1], 16) == (COOKIE if i == 2 or used else 0)
        origin = (20000 if used else 10000) + i
        assert int(x[2], 16) == origin
        assert int(end[1]) == int(not alarm)
        assert int(d[0]) < int(pair[0]) < int(end[0]) < at < int(cap[0]) < int(ret[0])
        assert d[3] == pair[1] and pair[1] != pair[2]
        assert int(cap[1], 16) == (int(d[2]) << 64) | int(d[3], 16)
        assert cap[1] == ret[1] and int(ret[2]) == int(not silent)
        assert muted == int(silent)
        if silent:
            assert at not in frames
            continue
        stamp = next(stamps)
        assert int(stamp[0]) > int(ret[0]) and int(stamp[1]) == 2048 + int(d[2])
        assert stamp[2] == d[3] + cap[2]
        raw = frames[at]
        v6 = mode.endswith("6")
        assert raw[12:14].hex() == ("86dd" if v6 else "0800")
        udp = raw[54 if v6 else 34 :]
        assert int.from_bytes(udp[2:4], "big") == 45000 + i
        pkt = udp[8:]
        signed = mode.startswith("signed")
        assert len(pkt) == (68 if signed else 48) and pkt[48:] == signature(
            pkt[:48], int(signed)
        )
        assert pkt[0] & 7 == 4 and (pkt[0] >> 6, pkt[1]) == (
            (3, 16) if alarm else (1, 2)
        )
        assert int.from_bytes(pkt[24:32], "big") == origin
        assert pkt[32:48].hex() == pair[1] + pair[2]
    return [
        mode,
        "hold" if held else "control",
        slots[0][0],
        applied,
        int(dec[1][0]),
        int(events["STAMP"][0][0]),
        int(dec[2][0]),
        len(events["SAVE"]),
        len(events["STAMP"]),
        sum(int(d[9]) for d in dec),
        sum(m for _, m in slots),
        int(xl[2][2], 16),
    ]


def collect(folder):
    yield [
        "mode",
        "scenario",
        "first_sfd_ns",
        "step_ns",
        "second_decision_ns",
        "first_return_ns",
        "third_decision_ns",
        "saves",
        "confirmations",
        "uses",
        "muted",
        "last_origin",
    ]
    for mode in MODES:
        for case in ("control", "hold"):
            compact, sfd = (
                read_trace(folder / profile / f"{mode}-{case}" / "trace.log")
                for profile in ("compact", "sfd")
            )
            assert compact == sfd, (mode, case)
            yield check(compact, mode, case == "hold")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    csv.writer(sys.stdout, lineterminator="\n").writerows(collect(Path(sys.argv[1])))
