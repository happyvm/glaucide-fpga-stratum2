#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check IPv6 NUD on complete split-clock tops, including SFD and FCS."""

import argparse
import csv
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from ipaddress import IPv6Address
from pathlib import Path
from struct import pack
from zlib import crc32

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(HERE.parents[1] / "cache/mii"))
from vectors import (
    GLOBAL,
    LEAD,
    LINK,
    LOCAL,
    ROUTER,
    SERVERS,
    A,
    B,
    C,
    O,
    R,
    S,
    advertisement,
    checksum,
)

SECOND = 50_000_000
WAIT = 1 << 26
PEERS = [ROUTER] + [IPv6Address(f"fe80::{n}").packed for n in (3, 4, 5)]
MACS = [A, B, C, bytes.fromhex("020000000045")]
SINGLE, SHARED, DISTINCT = range(3)
DELAY, EARLY, DEADLINE = -1, -2, -3
COLUMNS = (
    "profile",
    "sha256",
    "scenario",
    "margin",
    "accept_net",
    "rx_net",
    "first_reach_ticks",
    "multicast_sfd_net",
    "delay_net",
    "probe_sfd_net",
    "ack_net",
    "pause_net",
    "resume_net",
    "expire_net",
    "poll_sfd_net",
    "poll_macs",
    "elapsed_net",
    "skipped_net",
)


@dataclass(frozen=True)
class Case:
    # First NA is provisional unless a solicited first reply is requested.
    first: int = R | O
    seconds: int = 9
    kind: int = SINGLE
    # Reply to kth unicast NS, or one of DELAY, EARLY, DEADLINE.
    reply: int = 1
    flags: int = R | S | O
    mac: bytes | None = A
    lead: int = 440
    pause: int = 0
    hold: int = 0
    loss: bool = False
    # A second multicast response restores the gateway's role or MAC.
    recover: bool = False


CASES = {
    "confirm": Case(),
    "no-option": Case(reply=2, mac=None),
    "change": Case(mac=B),
    "delay": Case(reply=DELAY),
    "late": Case(reply=DEADLINE, seconds=10),
    "just-in": Case(reply=DEADLINE, lead=346, seconds=10),
    "just-out": Case(reply=DEADLINE, lead=344, loss=True, seconds=10),
    "late-unsolicited": Case(reply=DEADLINE, flags=R | O, loss=True, seconds=10),
    "pause-early": Case(reply=EARLY, pause=1, hold=35_000_000),
    "pause-first": Case(seconds=11, reply=0, pause=1, hold=35_000_000, loss=True),
    "pause-second": Case(seconds=12, reply=0, pause=2, hold=75_000_000, loss=True),
    "pause-third": Case(
        seconds=12, reply=2, flags=R | O, pause=3, hold=75_000_000, loss=True
    ),
    "rediscover": Case(seconds=71, reply=0, loss=True, recover=True),
    "demote": Case(flags=S | O, recover=True),
    "no-route": Case(first=O, reply=0, recover=True, seconds=3),
    "shared-router": Case(kind=SHARED),
    "four-neighbors": Case(kind=DISTINCT, flags=S | O, seconds=10),
    "age": Case(seconds=78, first=R | S | O),
}


def vectors(case):
    vec = [b""] * 9
    if case.kind == DISTINCT:
        for i, (ip, mac) in enumerate(zip(PEERS, MACS, strict=True)):
            vec[i] = advertisement(mac, O, ip)
            vec[i + 4] = advertisement(mac, case.flags, ip)
    else:
        vec[0] = advertisement(A, case.first)
        if case.reply:
            vec[4] = advertisement(case.mac, case.flags)
        if case.recover:
            vec[1] = advertisement(B, R | S | O)
    return b"".join((bytes([len(raw)]) + raw).ljust(128, b"\0") for raw in vec)


def classify(raw):
    """Classify by the actual bytes at TX, independently of internal events."""
    frame = raw[8:-4]
    assert raw[:8] == LEAD and raw[-4:] == pack("<I", crc32(frame))
    assert frame[6:14] == LOCAL + b"\x86\xdd"
    ip, mac = frame[14:], frame[:6]
    src, dst, payload = ip[8:24], ip[24:40], ip[40:]
    assert ip[0] >> 4 == 6 and int.from_bytes(ip[4:6], "big") == len(payload)
    assert checksum(src, dst, ip[6], payload) == 0
    if ip[6] == 58:
        assert ip[7] == 255 and src == LINK
        target = payload[8:24]
        assert target in PEERS and payload[:2] == b"\x87\x00"
        assert payload[4:8] == bytes(4) and payload[24:] == b"\x01\x01" + LOCAL
        if dst == target:
            assert mac == MACS[PEERS.index(target)]
            return "probe", target, mac
        assert mac == bytes.fromhex("3333ff") + target[-3:]
        assert dst == IPv6Address("ff02::1:ff00:0").packed[:13] + target[-3:]
        return "resolve", target, mac
    assert ip[6] == 17 and len(payload) == 56
    assert payload[2:6] == pack("!HH", 123, 56) and payload[6:8] != bytes(2)
    assert payload[8] == 0x23 and dst in PEERS + SERVERS
    assert src == (GLOBAL if dst in SERVERS else LINK)
    return "poll", dst, mac


def simulate(binary, work, name, margin):
    case = CASES[name]
    dest = work / f"{binary.name}-{name}-{margin}"
    dest.mkdir()
    (dest / "input.hex").write_text(vectors(case).hex(" ") + "\n")
    with (dest / "events").open("w") as log:
        subprocess.run(
            [
                "vvp",
                binary,
                f"+seconds={case.seconds}",
                f"+at_probe={case.reply}",
                f"+kind={case.kind}",
                f"+margin={margin}",
                f"+pause={case.pause}",
                f"+hold={case.hold}",
                f"+lead={case.lead}",
            ],
            cwd=dest,
            stdout=log,
            check=True,
            timeout=360,
        )
    return (dest / "events").read_text()


def check(log, case):
    def rows(name):
        return [s.split()[1:] for s in log.splitlines() if s.startswith(name + " ")]

    def values(name):
        return [[int(value) for value in row] for row in rows(name)]

    def times(name):
        return [int(row[0]) for row in rows(name)]

    def string(series):
        return " ".join(map(str, series))

    distinct = case.kind == DISTINCT
    denied = not case.first & R
    aged = bool(case.first & S)
    frames = [(int(t), *classify(bytes.fromhex(raw))) for t, raw in rows("FRAME")]

    def sent(kind):
        return [time for time, k, _, _ in frames if k == kind]

    resolves, probes, polls = map(sent, ("resolve", "probe", "poll"))
    ((elapsed, skipped, multi, uni, total),) = values("SUMMARY")
    assert elapsed == case.seconds * SECOND and 0 < skipped < elapsed
    assert [multi, uni, total] == list(map(len, (resolves, probes, polls)))
    assert multi == (4 if distinct else 1 + case.recover)
    expected_probes = (
        4
        if distinct
        else 3
        if case.loss or case.reply == DEADLINE
        else max(case.reply, int(case.reply == EARLY))
    )
    assert uni == expected_probes
    assert total == (
        1 if denied else 5 if case.seconds >= 70 else 4 if not case.kind else 16
    )

    # Every poll admitted to UDP must be visible once on MII and confirmed.
    # A role rejection is still a hit but must not trigger a NUD check.
    hits = [
        (int(t), bytes.fromhex(ip), bytes.fromhex(mac))
        for t, found, ip, mac in rows("LOOK")
        if int(found)
    ]
    packets = [(t, ip, mac) for t, k, ip, mac in frames if k == "poll"]
    assert packets[0][0] > resolves[int(denied)]
    if denied:
        assert len(hits) == 3 and all(
            ip == ROUTER and mac == A and t < resolves[1] for t, ip, mac in hits[:2]
        )
        hits = hits[2:]
    elif case.recover and not case.loss:
        # After R=0 the client may recheck the host mapping while the
        # producer is waiting for its guard against a preceding unicast.
        rejected = hits[3:-1]
        assert rejected and all(
            ip == ROUTER and mac == A and times("RX")[1] < t < resolves[1]
            for t, ip, mac in rejected
        )
        hits = hits[:3] + hits[-1:]
    for i, ((t, dst, mac), (lookup, ip, used), (handoff, slot), stamp) in enumerate(
        zip(packets, hits, values("SEND"), times("STAMP"), strict=True)
    ):
        index = i % 4 if case.kind else 0
        assert (
            slot == index
            and lookup < handoff < t < stamp < t + 500
            and t - lookup < 200
        )
        assert dst == (PEERS if distinct else SERVERS)[index]
        assert ip == (dst if distinct else ROUTER)
        changed = (case.recover and t > resolves[-1]) or (
            case.mac == B and t > times("RX")[-1]
        )
        assert mac == used == (MACS[index] if distinct else B if changed else A)

    # NS ownership, spacing, confirmation before any retry and after any pause.
    acks = values("ACK")
    solicitations = [(t, k, ip) for t, k, ip, _ in frames if k != "poll"]
    prior = {}
    for (t, k, ip), (ack, nud, pending, timer, count) in zip(
        solicitations, acks, strict=True
    ):
        assert t < ack < t + 10 and nud == (k == "probe")
        assert ip not in prior or t - prior[ip] >= SECOND
        prior[ip] = t
    assert [ip for _, k, ip in solicitations if k == "resolve"] == (
        PEERS if distinct else [ROUTER] * multi
    )
    assert [ip for _, k, ip in solicitations if k == "probe"] == (
        PEERS if distinct else [ROUTER] * uni
    )
    launched = [row for row in acks if row[1]]
    assert len(launched) == uni
    if case.recover and not denied and not case.loss:
        assert WAIT <= resolves[1] - launched[0][0] < WAIT + 200
    if case.pause:
        (paused,), (resume,) = times("PAUSE"), times("RESUME")
        assert resume - paused == case.hold
        assert times("END")[case.pause - 1] <= paused < resume < probes[case.pause - 1]
    else:
        assert not rows("PAUSE") and not rows("RESUME")
    for i, ((queued, owner), (ack, _, pending, timer, count)) in enumerate(
        zip(values("END"), launched, strict=True)
    ):
        slot = 1 << i if distinct else 1
        assert owner == slot and pending == (0 if case.reply == EARLY else slot)
        assert count == (0 if distinct else i) and timer == 0
        extra = case.hold if case.pause == i + 1 else 0
        assert 0 < probes[i] - queued - extra < 200
        if i and not distinct:
            assert WAIT <= probes[i] - launched[i - 1][0] - extra < WAIT + 200

    # Classify all accepted NAs and ensure unicast verification can never
    # masquerade as multicast completion in the NTP client.
    inputs = values("INPUT")
    responses = [index for t, index in inputs if index < 4]
    refreshes = [index for t, index in inputs if index >= 4]
    assert responses == list(range(multi))
    assert refreshes == list(range(4, 8 if distinct else 4 + bool(case.reply)))
    for (start, index), accepted, (t, na, learn, refresh, option) in zip(
        inputs, times("ACCEPT"), values("RX"), strict=True
    ):
        assert (
            start < accepted < t
            and na == 1
            and learn == (index < 4)
            and refresh == (index >= 4)
        )
        assert bool(option) == (index < 4 or case.mac is not None)
    assert rows("RESULT") == [
        [str(t), "1", (PEERS[i] if distinct else ROUTER).hex()]
        for i, (t, na, learn, refresh, option) in enumerate(
            r for r in values("RX") if r[2]
        )
    ]
    assert all(t < rx for t, rx in zip(resolves, times("RESULT"), strict=True))

    # Check that DELAY starts on actual use of a STALE cache binding and
    # neither a repeated send nor an unsolicited NA extends its lifetime.
    starts = []
    expires = []
    states = values("STATE")
    was_active = was_valid = 0
    for t, valid, stale, active, age, reach, timer, count in states:
        if active & ~was_active:
            starts.append(t)
            assert active & ~was_active == 1 << (len(starts) - 1)
            assert active & stale & valid == active
            if len(starts) == 1:
                assert timer == 5 * SECOND - 1 and count == 0
        if was_valid and not valid:
            expires.append(t)
        was_active, was_valid = active, valid
    assert len(starts) == (4 if distinct else int(not denied))
    if aged:
        assert 16 <= states[0][5] <= 45 and states[0][2:4] == [0, 0]
        assert states[1][0] == states[0][5] * SECOND and states[1][2:4] == [1, 0]
        assert states[1][0] < times("SEND")[4]
    for i, start in enumerate(starts):
        assert 0 < start - times("SEND")[4 if aged else i] < 5
        if uni:
            extra = case.hold if case.pause == i + 1 else 0
            due = start + 5 * SECOND
            if distinct and i:
                # The producer enforces one global guard after each NUD NS.
                due = max(due, launched[i - 1][0] + WAIT)
            assert due <= probes[i] - extra < due + 200
    if case.reply == DEADLINE:
        deadline = launched[-1][0] + WAIT
        assert times("ACCEPT")[-1] - deadline == 345 - case.lead
        assert times("RX")[-1] - deadline == 449 - case.lead
    if case.loss:
        assert len(expires) == 1
        if case.reply == DEADLINE and case.lead == 344:
            assert expires[0] == deadline + 2 and not states[-1][1]
        elif case.reply == DEADLINE:
            assert 0 < expires[0] - times("RX")[-1] < 5
        else:
            assert 0 < expires[0] - launched[-1][0] - WAIT < 5
        if case.recover:
            assert expires[0] < resolves[-1] < times("RESULT")[-1] < polls[-1]
    else:
        assert not expires
        if not denied:
            replies = [r[0] for r in values("RX") if r[3]]
            if case.reply == EARLY:
                assert paused < replies[0] < resume
            elif case.reply == DELAY:
                assert starts[0] < replies[0] < starts[0] + 5 * SECOND
            else:
                assert all(
                    launch < rx
                    for launch, rx in zip(probes[-len(replies) :], replies, strict=True)
                )
            for i, rx in enumerate(replies):
                (state,) = [row for row in states if row[0] == rx + 2]
                assert state[1] & (1 << i) and not (state[2] | state[3]) & (1 << i)
                if i == 0:
                    assert (
                        state[4] == 0 and 16 <= state[5] <= 45 and state[6:] == [0, 0]
                    )

    return (
        string(times("ACCEPT")),
        string(times("RX")),
        states[0][5] if aged else "",
        string(resolves),
        string(starts),
        string(probes),
        string(times("ACK")),
        string(times("PAUSE")),
        string(times("RESUME")),
        string(expires),
        string(polls),
        "".join("ABCD"[MACS.index(mac)] for _, _, mac in packets),
        elapsed,
        skipped,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("work", type=Path, help="empty temporary directory below out/")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument(
        "--recheck", action="store_true", help="reuse previous local simulator logs"
    )
    args = parser.parse_args()
    work = args.work.resolve()
    if not __debug__ or not work.is_relative_to(ROOT / "out") or not work.is_dir():
        parser.error("use an existing work directory below out/ and enable assertions")
    if not args.recheck and any(work.iterdir()):
        parser.error("use an empty work directory")
    digests = {}
    for name, folder in (("compact", "rtl"), ("sfd", "synth/rtl")):
        top = args.profiles / folder / "arty_top.v"
        digests[name] = hashlib.sha256(top.read_bytes()).hexdigest()
        if not args.recheck:
            subprocess.run(
                [
                    "iverilog",
                    "-g2012",
                    "-s",
                    "nud_tb",
                    "-o",
                    work / name,
                    HERE / "nud.sv",
                    top,
                    *(
                        ROOT / f"rtl/hdl/arty_debug_{k}.v"
                        for k in ("load", "sfd", "peers", "samples", "uart")
                    ),
                ],
                check=True,
                timeout=90,
            )
            (work / f"{name}.sha256").write_text(digests[name])
        else:
            assert (work / f"{name}.sha256").read_text() == digests[name]

    def run(job):
        case, margin, name = job
        if args.recheck:
            directory = work / f"{name}-{case}-{margin}"
            assert bytes.fromhex((directory / "input.hex").read_text()) == vectors(
                CASES[case]
            )
            log = (directory / "events").read_text()
        else:
            log = simulate(work / name, work, case, margin)
        try:
            return check(log, CASES[case])
        except Exception as e:
            raise AssertionError(job) from e

    jobs = [
        (case, margin, name)
        for case in CASES
        for margin in (40, 64)
        for name in digests
    ]
    # Start the two long traces first to avoid keeping all other workers idle.
    jobs.sort(key=lambda job: -CASES[job[0]].seconds)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    reference = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for (case, margin, name), row in zip(jobs, pool.map(run, jobs), strict=True):
            assert reference.setdefault(case, row[:-1]) == row[:-1]
            writer.writerow((name, digests[name], case, margin, *row))


if __name__ == "__main__":
    main()
