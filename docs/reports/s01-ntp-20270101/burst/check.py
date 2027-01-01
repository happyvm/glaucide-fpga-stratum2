#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Match every poll to its publication and returned nonce on both simulation tops."""

import csv
import sys
from collections import defaultdict, deque
from ipaddress import IPv4Address
from pathlib import Path
from zlib import crc32

from simulate import cases, jobs

from tools.mixed.check_arty_channels import FRENCH_UPSTREAMS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import budget

g = cases.gen


def frames(rec):
    for (time, data), (c,), (t, cap), (u, stamp), (cyc, n) in zip(
        rec["WIRE"], rec["COMMIT"], rec["CAP"], rec["RET"], rec["LENGTH"], strict=True
    ):
        assert cap == stamp and int(c) < int(time) < int(t) < int(u)
        frame = bytes.fromhex(data)[8:]
        assert crc32(frame[:-4]) == int.from_bytes(frame[-4:], "little")
        assert int(n) == (len(frame) + 3) // 4
        if frame[12:14] != b"\x08\x00" or frame[23] != 17:
            continue
        ip = g.ipv4.IPv4Packet.parse(frame[14:-4])
        udp = g.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        if udp.dport != 123:
            continue
        pkt = g.ntp.NtpPacket.parse(udp.payload)
        assert (
            not pkt.extensions and pkt.mode == 3 and pkt.xmit_ts and ip.src == g.LOCAL
        )
        assert len(frame) == 94
        peer = list(FRENCH_UPSTREAMS).index(str(IPv4Address(ip.dst)))
        fold = int.from_bytes(ip.dst[:2], "big") ^ int.from_bytes(ip.dst[2:], "big")
        slot = (fold & 1023) ^ (fold >> 10)
        cookie = ((2048 | slot) << 128) | (pkt.xmit_ts << 64) | int(cap, 16)
        yield (
            peer,
            495 + int(cyc) * 20,
            int(c),
            int(time),
            int(time) + 80 * len(frame),
            cookie,
        )


def analyze(root, job, limits):
    name = job[0]

    def lines(profile):
        return [
            s
            for s in (root / profile / "suite" / name / "events")
            .read_text()
            .splitlines()
            if not s.startswith("- ")
        ]

    raw = lines("compact")
    assert raw == lines("sfd")
    rec = defaultdict(list)
    for line in raw:
        tag, *values = line.split()
        rec[tag].append(values)
    ((expiry,),) = rec["TIMERS"]
    assert int(expiry) == 465 + job[2] * 20
    presentations = deque()
    held = False
    for port in rec["PORT"]:
        t, offer, accepted, *_ = map(int, port)
        if offer & 1 and not held:
            presentations.append(t)
        held = bool(offer & 1 and not accepted & 1)
    assert not held and len(presentations) == 4
    uq4 = deque()
    pubs = []
    for event in rec["STEPS"]:
        t, _take, grants, uq, ut, _full, _used, _s4, _s6 = map(int, event)
        if uq & 1:
            uq4.append(t if grants & 1 else None)
        if ut & 1:
            grant = uq4.popleft()
            if grant is not None:
                pubs.append((grant, t))
    assert not uq4 and len(pubs) == 4
    rows = []
    for offer, poll, arm, ack, pub, image in zip(
        rec["OFFER"],
        rec["POLL"],
        rec["ARM"],
        rec["ACK"],
        pubs,
        frames(rec),
        strict=True,
    ):
        send, mask = map(int, offer)
        assert send + 20 == presentations.popleft()
        grant, state, used, full, ut4, arb = map(int, poll)
        word40, armed = map(int, arm)
        returned, hit, stamp = ack
        confirmed = int(returned)
        start, publication = pub
        peer, net, commit, sfd, fcs, cookie = image
        assert mask == armed == int(hit) == 1 << peer and cookie == int(stamp, 16)
        assert (
            int(expiry)
            < send
            < grant
            < word40
            < publication
            < net
            < commit
            < sfd
            < confirmed
        )
        assert start == grant and publication - word40 == 140
        assert grant - (send + 20) <= budget.POLL
        assert publication - grant <= 8 * 20 + budget.UDP + 64 * 20
        assert net - publication <= budget.UDP and confirmed <= fcs + budget.RETURN
        for key, origin in (("poll4_udp_grant", grant), ("poll4_word40", word40)):
            for event, col in zip(
                (net, commit, sfd, fcs, confirmed),
                ("net_ns", "commit_ns", "sfd_ns", "fcs_ns", "feedback_ns"),
                strict=True,
            ):
                assert event - origin <= int(limits[key][col])
        rows.append(
            [
                name,
                peer,
                state,
                used,
                full,
                ut4,
                arb,
                grant - send - 20,
                publication - grant,
                net - grant,
                commit - grant,
                fcs - grant,
                confirmed - publication,
                confirmed - grant,
                confirmed - word40,
            ]
        )
    assert sorted(x[1] for x in rows) == list(range(4))
    return rows


def main(root, out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with (HERE.parent / "bounds.csv").open() as source:
        limits = {r["flow"]: r for r in csv.DictReader(source)}
    rows = [row for job in jobs() for row in analyze(root, job, limits)]
    assert len(rows) == 48
    for label in ("run-770-8", "run-770-19"):
        sample = [row for row in rows if row[0] == label]
        assert [row[2] for row in sample] == [0, 3, 3, 3]
        assert all(row[3] == 1024 and row[4] for row in sample)
        assert sample[-1][5]
    with out.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "case",
                "peer",
                "udp4_st",
                "store_words",
                "full",
                "ut4r",
                "arb4_st",
                "offer_grant_ns",
                "grant_pub_ns",
                "grant_net_ns",
                "grant_commit_ns",
                "grant_fcs_ns",
                "pub_ack_ns",
                "grant_ack_ns",
                "word40_ack_ns",
            ]
        )
        writer.writerows(rows)
    print(
        "per profile, cases polls prior full both",
        len(rows) // 4,
        len(rows),
        sum(r[2] != 0 for r in rows),
        sum(r[4] for r in rows),
        sum(r[4] and r[2] != 0 for r in rows),
    )
    for label, subset in (
        ("all", rows),
        ("with prior", [r for r in rows if r[2]]),
        ("full with prior", [r for r in rows if r[2] and r[4]]),
    ):
        print(
            label,
            "max grant to pub / FCS / ack, pub to ack, word40 to ack (ns)",
            *(max(r[idx] for r in subset) for idx in (8, 11, 13, 12, 14)),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
