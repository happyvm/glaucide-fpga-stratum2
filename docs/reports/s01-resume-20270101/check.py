#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all store inputs against the MAC, MII pins and returned cookies."""

import csv
import runpy
import sys
from collections import Counter, defaultdict
from functools import reduce
from ipaddress import IPv4Address
from itertools import chain
from operator import xor
from pathlib import Path
from struct import iter_unpack
from zlib import crc32

from run import MODES, basic, cases, shifted

from tools.mixed.check_arty_channels import FRENCH_UPSTREAMS

g = cases.gen
Q = 1 << 32
EPOCH = 3644784300
PRE = b"\x55" * 7 + b"\xd5"
STORE = runpy.run_path(
    str(Path(__file__).resolve().parent.parent / "store-20261231/budget.py")
)["BOUND_NS"]
assert STORE == 493550


def split(lines):
    rec = defaultdict(list)
    for line in lines:
        label, t, *args = line.split()
        rec[label].append([int(t), *args])
    return rec


def third_sys(t):
    return t - (t - 5) % 10 + 30


def images(rec):
    packet = b""
    for t, word in rec["INPUT"]:
        beat = int(word, 16)
        keep = (beat >> 2) & 15
        assert keep in (8, 12, 14, 15)
        packet += (beat >> 6).to_bytes(4, "big")[: keep.bit_count()]
        if beat & 2:
            yield t, packet, bool(beat & 1)
            packet = b""
        else:
            assert keep == 15 and not beat & 1
    assert not packet


def decode(raw, job, rx, abort):
    if not abort:
        assert crc32(raw[:-4]) == int.from_bytes(raw[-4:], "little")
        raw = raw[:-4]
    assert raw[6:12] == g.BOARD
    if raw[12:14] == b"\x08\x06":
        assert raw[:6] == b"\xff" * 6 and not abort
        assert g.arp.ArpPacket.parse(raw[14:]) == g.arp.ArpPacket(
            g.arp.OP_REQUEST, g.BOARD, g.LOCAL, bytes(6), g.GATEWAY
        )
        return "arp", None, 0, None
    assert raw[:6] == g.CLIENT
    v6 = raw[12:14] == b"\x86\xdd"
    assert v6 or raw[12:14] == b"\x08\x00"
    ip = (g.ipv6.IPv6Packet if v6 else g.ipv4.IPv4Packet).parse(raw[14:])
    assert ip.build() == raw[14:]
    expected = g.LINK_LOCAL if v6 else (g.REMOTE, g.LOCAL)
    if (ip.next_header if v6 else ip.proto) != 17:
        assert not abort and (ip.dst, ip.src) == expected
        echo = (
            g.icmpv6.Icmpv6Echo.parse(ip.src, ip.dst, ip.payload)
            if v6
            else g.icmp.IcmpEcho.parse(ip.payload)
        )
        kind = "long6" if v6 else "long4"
        assert job.plan[echo.seq] == kind and echo.ident == 0x1234
        assert echo.type == (129 if v6 else 0) and echo.data == bytes([echo.seq]) * (
            1452 if v6 else 1472
        )
        return kind, echo.seq, 0, None
    assert ip.payload[6:8] != bytes(2)
    if abort:
        # The aborting FCS writer clears the last byte. This partial
        # input must never reach the MAC or produce a confirmation.
        assert ip.payload[-1] == 0 and int.from_bytes(ip.payload[4:6], "big") == len(
            ip.payload
        )
        udp = g.udp.UdpDatagram(
            int.from_bytes(ip.payload[:2], "big"),
            int.from_bytes(ip.payload[2:4], "big"),
            ip.payload[8:],
        )
    else:
        udp = g.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert udp.build(ip.src, ip.dst) == ip.payload
    pkt = g.ntp.NtpPacket.parse(udp.payload)
    assert pkt.vn == 4
    fold = reduce(xor, (x for (x,) in iter_unpack(">H", ip.dst)))
    slot = (fold & 1023) ^ (fold >> 10) ^ (0x2D5 if v6 else 0)
    if udp.dport == 123:
        assert (
            not abort
            and not v6
            and ip.src == g.LOCAL
            and str(IPv4Address(ip.dst)) in FRENCH_UPSTREAMS
        )
        assert pkt.mode == 3 and not pkt.extensions and pkt.xmit_ts
        return "poll", None, ((2048 | slot) << 64) | pkt.xmit_ts, None
    idx = udp.dport - 45000
    kind = job.plan[idx]
    assert kind in MODES and kind.endswith("6") == v6
    assert udp.sport == 123 and (ip.dst, ip.src) == expected
    assert pkt.orig_ts == 10000 + idx and pkt.mode == 4
    signed = kind.startswith("signed")
    ext = cases.signature(udp.payload[:48], int(signed))
    assert pkt.extensions == (ext[:-1] + bytes(1) if signed and abort else ext)
    assert len(raw) + 4 == cases.profiles[kind]
    if signed:
        slot = 1024
    at = rx[idx]
    changed = bool(job.step and job.step < at)
    assert (pkt.li, pkt.stratum) == ((3, 16) if changed else (0, 2))
    t2 = pkt.recv_ts - ((EPOCH + (job.sign if changed else 0)) << 32)
    assert abs(t2 * 1e9 / Q - (at - 485)) < 45
    return kind, idx, (slot << 64) | pkt.recv_ts, pkt.xmit_ts


def inspect(job, lines):
    rec = split(lines)
    suite = job.name.split("-")[0]
    group = job.name.split("-")[3] if suite == "jump" else suite
    assert len(rec["END"]) == 1 and bool(int(rec["FULL"][0][1])) == (suite == "full")
    stop = job.stop
    elapsed = job.duration if stop else 0
    resume = stop + elapsed
    assert rec["PAUSE"] == ([[stop]] if stop else [])
    assert rec["RESUME"] == ([[resume]] if stop else [])
    assert rec["STEP"] == (
        [[job.step, f"{(job.sign << 64) % (1 << 96):024x}"]] if job.sign else []
    )
    assert [t for t, *_ in rec["EPOCH"]] == ([job.step + 10] if job.sign else [])

    def active(t):
        return t - min(elapsed, max(t - stop, 0))

    def tx_time(t):
        # t counts active clock periods from time zero.
        return t + (elapsed if stop and t > stop else 0)

    ix = [i for i, k in enumerate(job.plan) if isinstance(k, str)]
    rx = {i: t for i, (t,) in zip(ix, rec["RX"], strict=True)}
    want = [i for i in ix if job.plan[i] in MODES]
    if suite == "pair":
        assert rx[want[1]] - rx[want[0]] == 12320 + job.plan[want[0] + 1] * 40
        assert rec["ADMIT"][0][0] < rec["POLL"][0][0] < rec["ADMIT"][1][0]
    assert len(rec["POLL"]) == int(bool(job.sign or job.due >= 0))
    admissions = {
        i: (a, l, int(abort))
        for i, (a, lock), (l, abort) in zip(
            want, rec["ADMIT"], rec["LAST"], strict=True
        )
    }
    seen = []
    controls = []
    commits = []
    results = []
    for (t, raw, abort), (fin,) in zip(images(rec), rec["FIN"], strict=True):
        assert fin < t
        label, i, cookie, t3 = decode(raw, job, rx, abort)
        if label in MODES:
            seen.append(i)
            admit, last, flag = admissions[i]
            assert rx[i] < admit < last < fin and flag == abort
            assert abort == (group == "rollback" and i == want[0])
            assert active(t) - active(admit) <= 12614700
        else:
            controls.append((label, i))
        if abort:
            assert rec["REWIND"] == [[t]]
            results.append((i, "rewind", 0, t, t, 0, 0))
        else:
            commits.append((t, raw, label, i, cookie, t3))
    assert seen == want and len(rec["REWIND"]) == int(group == "rollback")
    assert Counter(controls) == Counter(
        [("arp", None)]
        + [("poll", None)] * len(rec["POLL"])
        + [(s, i) for i, s in enumerate(job.plan) if s in ("long4", "long6")]
    )
    if suite == "pair":
        assert [x[2] for x in commits[-3:]] == ["signed6", "poll", job.plan[want[1]]]
    expected_mac = []
    expected_pin = []
    stamps = []
    ends = []
    for seq, (entry, commit, start, sfd, capture, ret, resolution) in enumerate(
        zip(
            commits,
            rec["COMMIT"],
            rec["START"],
            rec["SFD"],
            rec["CAP"],
            rec["RET"],
            rec["RESOLVE"],
            strict=True,
        )
    ):
        t, raw, kind, i, cookie, t3 = entry
        assert commit == [t, f"{cookie:019x}", str(seq)]
        b, tick = start
        tick = int(tick)
        assert t < b and b % 40 == (job.phase + 20) % 40

        def pin(k, start=b):
            return tx_time(active(start) + 40 * k)

        assert sfd == [pin(15), str(tick + 15)]
        if ends:
            assert active(b) - active(ends[-1]) >= 1000
        assert not stop or not (stop < b < resume)
        cap, stamp, target, outside, pending, reject = capture
        stamp = int(stamp, 16)
        assert cap == third_sys(sfd[0])
        base = EPOCH + (job.sign if job.step and job.step < cap else 0)
        expected = (base << 32) + (((cap - 485) // 10 * 184467440737) >> 32) - 86
        assert stamp == expected
        assert ret == [
            third_sys(resolution[0]),
            f"{cookie:019x}",
            f"{stamp:016x}",
            str(seq),
            resolution[1],
        ]
        # Check that the TX resolution is in-frame and phased to an active edge.
        count = 16 + 2 * len(raw)
        assert 15 < int(resolution[2]) - tick < count
        assert resolution[0] == pin(int(resolution[2]) - tick)
        end = pin(count - 1)
        ends.append(end)
        assert active(end) - active(t) <= STORE
        ok = resolution[1] == "1"
        visible = count
        if kind in MODES:
            assert int(target, 16) == (1 << 64) + t3 - 343
            drift = stamp - t3
            assert bool(int(outside)) == (abs(drift) > 429)
            if i == want[-1] or suite in ("ref", "pair"):
                expected_ok = True
            elif suite == "jump":
                expected_ok = group in ("capture", "after")
                if not expected_ok:
                    visible = 18
            else:
                expected_ok = i == want[0] and stop > sfd[0]
                if not expected_ok:
                    visible = 12 if i == want[0] else 0
            assert ok == expected_ok and (not ok) == bool(int(reject))
            assert (not ok) == (bool(int(pending)) or abs(drift) > 429)
            results.append(
                (
                    i,
                    "ok" if ok else "drop",
                    visible,
                    t,
                    end,
                    sfd[0],
                    abs(drift) if ok else 0,
                )
            )
        else:
            assert ok
        if ok:
            stamps.append((ret[0], (cookie << 64) | stamp))
        for j, byte in enumerate(raw):
            expected_mac.append(
                (pin(0 if not j else 16 + 2 * j), byte * 4 + 2 * (j + 1 == len(raw)))
            )
        for j in range(visible):
            byte = (PRE + raw)[j // 2]
            expected_pin.append((pin(j), (byte >> (4 * (j % 2))) & 15, tick + j))
    assert [(t, int(v, 16)) for t, v in rec["MAC"]] == expected_mac
    assert [(t, int(v, 16), int(n)) for t, v, n in rec["PIN"]] == expected_pin
    for (t, stamp), (send, x), (net, y) in zip(
        stamps, rec["SEND"], rec["NET"], strict=True
    ):
        assert t < send < net and int(x, 16) == int(y, 16) == stamp
    assert [i for i, *_ in results] == want and results[-1][1] == "ok"

    # TX rising edges in the half-open interval (u,v], excluding the pause.
    def ticks(u, v):
        def index(t):
            return (active(t) - job.phase - 20) // 40

        return index(v) - index(u)

    if stop:
        assert ends[1] > stop and int(rec["START"][1][0]) < stop
        assert rx[want[-1]] > resume
    if job.step:
        assert rx[want[-1]] > job.step
    svc = []
    for j, (idx, outcome, pins, commit, end, sfd, delta) in enumerate(results):
        admit, last, _ = admissions[idx]
        assert admit < last < commit <= end
        if outcome == "ok":
            assert delta <= 429
        if suite == "jump" and j == 0:
            when = job.step
            if group == "rollback":
                assert admit < when < last and outcome == "rewind"
            elif group == "route":
                assert admit < when < last and outcome == "drop"
            elif group == "committed":
                assert commit < when < sfd - 100
            elif group == "before":
                assert sfd - 10 < when < sfd
            elif group == "between":
                assert sfd < when < third_sys(sfd)
            elif group == "capture":
                assert when == third_sys(sfd)
            else:
                assert group == "after" and when == third_sys(sfd) + 10
        svc.append(
            [
                job.name,
                idx,
                job.plan[idx],
                outcome,
                pins,
                end - admit,
                end - admit - (active(end) - active(admit)),
                active(commit) - active(admit),
                active(end) - active(commit),
                active(end) - active(admit),
                ticks(admit, end),
                ticks(resume, end) if stop and admit < resume else "",
                round(delta * 1e9 / Q, 3) if outcome == "ok" else "",
            ]
        )
    # The fixed prefix excludes frames committed AFTER resumption.
    prefix = max(
        (
            ticks(resume, end)
            for (t, *_), end in zip(commits, ends, strict=True)
            if stop and t <= resume < end
        ),
        default=0,
    )
    assert prefix <= (STORE + 39) // 40
    all_ticks = ticks(resume, ends[-1]) if stop else ""
    dropped = Counter(r[2] for r in results if r[1] == "drop")
    info = [
        job.name,
        suite,
        job.phase,
        job.sign,
        elapsed,
        int(rec["FULL"][0][1]),
        len(commits),
        len(stamps),
        len(want),
        len(rec["REWIND"]),
        dropped[0],
        dropped[12],
        dropped[18],
        prefix,
        all_ticks,
        max(active(e) - active(c[0]) for c, e in zip(commits, ends, strict=True)),
    ]
    return info, svc


def read(path):
    return [x for x in path.read_text().splitlines() if not x.startswith("-")]


def negative(root):
    job = next(j for j in shifted(root) if j.name == "jump-8-signed6-between-+1")
    original = read(root / job.name / "events")
    for tag in ("NET", "RET", "PIN", "MAC", "INPUT"):
        data = original.copy()
        indexes = [i for i, line in enumerate(data) if line.startswith(tag + " ")]
        if tag == "NET":
            data.insert(indexes[1], data[indexes[0]])
        else:
            pos = indexes[-1] if tag != "RET" else indexes[1]
            row = data[pos].split()
            if tag == "RET":
                row[-1] = "1"
            else:
                row[2] = f"{int(row[2], 16) ^ ((1 << 37) if tag == 'INPUT' else 1):x}"
            data[pos] = " ".join(row)
        try:
            inspect(job, data)
        except (AssertionError, ValueError):
            print(tag, "mutation rejected")
        else:
            raise AssertionError(tag)


def write(path, title, rows):
    with path.open("w") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(title.split())
        writer.writerows(rows)


def main(path, out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    compact = path / "compact/suite"
    sfd = path / "sfd/suite"
    jobs = list(chain(basic(), shifted(compact)))
    assert len({j.name for j in jobs}) == len(jobs) == 664
    assert (
        {j.name for j in jobs}
        == {f.name for f in compact.iterdir()}
        == {f.name for f in sfd.iterdir()}
    )
    stats = []
    replies = []
    for job in jobs:
        lines = read(compact / job.name / "events")
        assert lines == read(sfd / job.name / "events"), job.name
        info, svc = inspect(job, lines)
        stats.append(info)
        replies.extend(svc)
    negative(compact)
    write(
        out / "cases.csv",
        "case suite phase_ns sign pause_ns full_sys commits confirmed replies rewinds silent cut12 cut18 prefix_tx drain_tx max_commit_active_ns",
        stats,
    )
    write(
        out / "replies.csv",
        "case rx_index mode result nibbles admission_end_ns pause_overlap_ns active_before_store_ns active_after_store_ns active_total_ns active_tx after_resume_tx abs_t3_stamp_ns",
        replies,
    )
    print(
        "per profile",
        len(stats),
        "cases",
        len(replies),
        "replies",
        Counter(row[3] for row in replies),
    )
    print(
        "commits confirmations",
        sum(row[6] for row in stats),
        sum(row[7] for row in stats),
    )
    print("pauses jumps full", *(sum(bool(r[i]) for r in stats) for i in [4, 3, 5]))
    print(
        "max prefix TX, drain TX, active commit ns",
        *(max(r[i] for r in stats if r[i] != "") for i in (13, 14, 15)),
    )
    print(
        "max reply wall ns, active before after total ns, active TX, resume TX, abs T3 ns",
        *(max(r[i] for r in replies if r[i] != "") for i in (5, 7, 8, 9, 10, 11, 12)),
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
