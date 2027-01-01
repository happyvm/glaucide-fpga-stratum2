#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Match every accepted request, admission, frame and timestamp on both sides of LI."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zlib import crc32

from run import HERE, cases, jobs, plan


def lines(path):
    return [s for s in path.read_text().splitlines() if not s.startswith("- ")]


def audit(root, job, limits):
    name, li, kind, _, ticks = job
    data = lines(root / name / "compact")
    assert data == lines(root / name / "sfd")
    trace = defaultdict(list)
    for line in data:
        tag, *values = line.split()
        trace[tag].append(values)
    ((start, guard, boundary, command, applied, tag, opening, blocked),) = [
        list(map(int, r)) for r in trace["TIMES"]
    ]
    assert start < guard < boundary < command < applied < tag < opening
    # Require two different controls actually admitted under mask, with
    # eligibility acquired at an earlier opening in the same reservation.
    deferred = {int(mask): int(t) for t, mask in trace["DEFER"]}
    bit = 4 if kind == "signed4" else 8
    assert len(trace["DEFER"]) == 2 and set(deferred) == {16, bit}
    ports = [list(map(int, x)) for x in trace["PORT"]]
    for b, t in deferred.items():
        (i,) = [i for i, p in enumerate(ports) if p[0] == t]
        assert ports[i][4] and ports[i][2] & b and ports[i][7] & b and t < guard
        j = max(j for j in range(i) if not ports[j][4])
        assert all(p[1] & b and not p[2] & b for p in ports[j:i])
    expected = plan(kind)
    signed = {j for j, x in enumerate(expected) if x in cases.profiles}
    polls = sum(p[2] & 1 for p in ports)
    requests = {}
    for t, port, masked in trace["REQUEST"]:
        i = int(port) - 45000
        assert i in signed and i not in requests
        assert bool(int(masked)) == (guard <= int(t) < opening)
        requests[i] = (int(t), int(masked))
    frames_rx = [int(value) for (value,) in trace["RX"]]
    assert len(frames_rx) == sum(isinstance(item, str) for item in expected)
    starts = iter(frames_rx)
    sfd_rx = {i: next(starts) for i, x in enumerate(expected) if isinstance(x, str)}
    assert requests.keys() == signed and blocked == sum(
        mask for t, mask in requests.values()
    )
    accepted = {}
    retired = set()
    for t, port, err in trace["RP"]:
        i = int(port) - 45000
        assert i not in accepted and i not in retired
        arrival, masked = requests[i]
        assert not masked and arrival < int(t)
        if int(err):
            assert arrival < guard <= int(t) < boundary
            retired.add(i)
        else:
            assert int(t) < guard or int(t) >= opening
            accepted[i] = int(t)
    assert retired == ({774} if ticks == 649250 else set())
    assert {i for i, (t, m) in requests.items() if not m} == accepted.keys() | retired
    assert blocked == (6 if retired else 2)
    want = Counter(
        x
        for x in expected
        if isinstance(x, str) and x not in cases.profiles and x != "learn"
    )
    want["arp"] += 1
    want["poll"] += polls
    got = Counter()
    words = set()
    ids = set()
    delays = []
    residual = []
    error = []
    code = Counter()
    controls = Counter()
    for (time, hex_data), (at, cap), (back, ret), (commit,) in zip(
        trace["WIRE"], trace["CAP"], trace["RET"], trace["COMMIT"], strict=True
    ):
        tx = int(time)
        stamp = int(cap, 16)
        raw = bytes.fromhex(hex_data)
        assert raw[:8] == b"\x55" * 7 + b"\xd5"
        frame = raw[8:]
        end = tx + len(frame) * 80
        assert end < boundary or tx - 600 > applied
        assert crc32(frame[:-4]) == int.from_bytes(frame[-4:], "little")
        assert int(commit) < tx <= int(at) < int(back)
        assert cap == ret
        base = ((3644697600 - (li == 2)) << 32) - (1 << 26)
        if tx >= applied:
            base += (1 if li == 2 else -1) << 32
        assert abs((stamp - base) * 1e9 / 2**32 - (tx - start)) < 20
        eth = frame[12:14]
        if eth == b"\x08\x06":
            got["arp"] += 1
            if got["arp"] == 2:
                assert deferred[16] < int(commit) < end < boundary
                controls["arp"] = end - deferred[16]
            continue
        v6 = eth == b"\x86\xdd"
        assert v6 or eth == b"\x08\x00"
        ip = frame[14:-4]
        proto = ip[6 if v6 else 9]
        body = ip[40 if v6 else 20 :]
        if proto != 17:
            assert proto == (58 if v6 else 1)
            if v6 and body[0] == 136:
                got["nd"] += 1
                continue
            assert body[0] == (129 if v6 else 0)
            i = int.from_bytes(body[6:8], "big")
            assert expected[i] == ("short6" if v6 else "short4") and i not in ids
            got[expected[i]] += 1
            ids.add(i)
            if i == (776 if bit == 4 else 777):
                assert deferred[bit] < int(commit) < end < boundary
                controls["icmp"] = end - deferred[bit]
            continue
        src, dst = (ip[8:24], ip[24:40]) if v6 else (ip[12:16], ip[16:20])
        assert body[6:8] != bytes(2)
        udp = cases.gen.udp.UdpDatagram.parse(src, dst, body)
        if udp.dport == 123:
            got["poll"] += 1
            continue
        i = udp.dport - 45000
        assert (
            i in accepted
            and i not in words
            and udp.sport == 123
            and expected[i] == ("signed6" if v6 else "signed4")
        )
        assert accepted[i] < int(commit)
        pkt = cases.gen.ntp.NtpPacket.parse(udp.payload)
        assert pkt.mode == 4 and pkt.orig_ts == 10000 + i
        assert pkt.extensions == cases.signature(udp.payload[:48], 1)
        words.add(i)
        limit = limits["reply6_signed_last" if v6 else "reply4_signed_last"]
        assert end - accepted[i] <= int(limit["fcs_ns"]) and int(commit) - accepted[
            i
        ] <= int(limit["commit_ns"])
        assert tx - accepted[i] <= int(limit["sfd_ns"])
        assert int(back) - accepted[i] <= int(limit["feedback_ns"])
        if accepted[i] < guard:
            assert (pkt.li, pkt.stratum) == (li, 2)
            assert guard < end < boundary
            delays.append(end - accepted[i])
            residual.append(boundary - end)
        else:
            assert pkt.li == 3 and pkt.stratum in (0, 16)
            code[pkt.stratum] += 1
        if pkt.stratum:
            assert abs((stamp - pkt.recv_ts) * 1e9 / 2**32 - (tx - sfd_rx[i])) < 45
            error.append(abs(pkt.xmit_ts - stamp) * 1e9 / 2**32)
        else:
            assert (
                pkt.ref_id == b"RATE"
                and pkt.recv_ts == pkt.orig_ts & ~3 | 2
                and pkt.xmit_ts == pkt.orig_ts | 3
            )
    assert words == accepted.keys() and got == want
    assert sum(code.values()) == 2 and max(error) < 100
    assert set(controls) == {"arp", "icmp"}
    assert controls["arp"] <= int(limits["arp_grant"]["fcs_ns"])
    assert controls["icmp"] <= int(limits["control_ip_grant"]["fcs_ns"])
    return [
        name,
        len(trace["WIRE"]),
        len(requests),
        len(delays),
        blocked,
        len(retired),
        code[0],
        code[16],
        guard - start,
        guard - deferred[16],
        guard - deferred[bit],
        controls["arp"],
        controls["icmp"],
        max(delays),
        min(residual),
        round(max(error), 3),
    ]


def main(root):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with (HERE.parents[1] / "s01-ntp-20270101/bounds.csv").open() as fp:
        limits = {row["flow"]: row for row in csv.DictReader(fp)}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "case",
            "frames",
            "requests",
            "pre_guard",
            "guard_blocked",
            "aborts",
            "post_rate",
            "post_16",
            "notice_ns",
            "arp_to_guard_ns",
            "icmp_to_guard_ns",
            "arp_to_fcs_ns",
            "icmp_to_fcs_ns",
            "max_pre_rp_fcs_ns",
            "min_margin_ns",
            "max_abs_t3_capture_ns",
        ]
    )
    for job in jobs():
        writer.writerow(audit(root, job, limits))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
