#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare matched requests using the simulated MII pins and retired timestamps."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from zlib import crc32

from replay_cases import cases, jobs, locked_jobs


def read(folder, name):
    return [
        line
        for line in (folder / "suite" / name / "events").read_text().splitlines()
        if not line.startswith("- ")
    ]


def parse(lines, job):
    name, plan, due, _phase = job
    records = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        records[tag].append(values)
    ((start, acc),) = records["TIME"]
    assert int(acc, 16) == 0
    start = int(start)
    rx = [int(v) for (v,) in records["RX"]]
    assert len(rx) == sum(isinstance(s, str) for s in plan)
    rxiter = iter(rx)
    received = {j: next(rxiter) for j, s in enumerate(plan) if isinstance(s, str)}
    want = {j for j, s in enumerate(plan) if s in cases.profiles}
    controls = Counter({"learn": 1})
    locked = name.startswith("lock-")
    base = (3644784300 << 32) if locked else 0
    by_id = {}
    for (time, data), (_, cap), (_, ret), (commit,) in zip(
        records["WIRE"], records["CAP"], records["RET"], records["COMMIT"], strict=True
    ):
        assert cap == ret
        tx = int(time)
        stamp = int(cap, 16)
        raw = bytes.fromhex(data)
        assert raw[:8] == b"\x55" * 7 + b"\xd5"
        frame = raw[8:]
        assert crc32(frame[:-4]) == int.from_bytes(frame[-4:], "little")
        assert abs((stamp - base) * 1e9 / 2**32 - (tx - start)) < 20
        eth = frame[12:14]
        if eth == b"\x08\x06":
            controls["arp"] += 1
            continue
        v6 = eth == b"\x86\xdd"
        assert v6 or eth == b"\x08\x00"
        ip = frame[14:-4]
        proto = ip[6 if v6 else 9]
        body = ip[40 if v6 else 20 :]
        if proto != 17:
            assert proto == (58 if v6 else 1)
            if v6 and body[0] == 136:
                controls["nd"] += 1
            else:
                assert body[0] == (129 if v6 else 0)
                idx = int.from_bytes(body[6:8], "big")
                assert plan[idx] in ("short4", "short6", "long4", "long6")
                controls[plan[idx]] += 1
            continue
        src, dst = (ip[8:24], ip[24:40]) if v6 else (ip[12:16], ip[16:20])
        assert body[6:8] != bytes(2)
        udp = cases.gen.udp.UdpDatagram.parse(src, dst, body)
        if udp.dport == 123:
            controls["poll"] += 1
            continue
        idx = udp.dport - 45000
        assert idx in want and idx not in by_id and udp.sport == 123
        token = plan[idx]
        assert len(frame) == cases.profiles[token] and token.endswith("6") == v6
        pkt = cases.gen.ntp.NtpPacket.parse(udp.payload)
        assert pkt.mode == 4 and pkt.orig_ts == 10000 + idx
        assert pkt.extensions == cases.signature(
            udp.payload[:48], int(token.startswith("signed"))
        )
        delay = tx - received[idx]
        if pkt.stratum == 0:
            assert not locked and pkt.ref_id == b"RATE"
            assert (
                pkt.recv_ts == pkt.orig_ts & ~3 | 2 and pkt.xmit_ts == pkt.orig_ts | 3
            )
        else:
            assert (pkt.li, pkt.stratum) == ((0, 2) if locked else (3, 16))
            assert abs((stamp - pkt.recv_ts) * 1e9 / 2**32 - delay) < 45, (
                name,
                idx,
                stamp,
                pkt.recv_ts,
                delay,
                received[idx],
                tx,
                (stamp - pkt.recv_ts) * 1e9 / 2**32 - delay,
            )
        assert received[idx] < int(commit) < tx
        by_id[idx] = (
            delay,
            round((pkt.xmit_ts - stamp) * 1e9 / 2**32, 3) if pkt.stratum else None,
            round((pkt.xmit_ts - base) * 1e9 / 2**32 - (tx - start), 3)
            if pkt.stratum
            else None,
            int(commit) - received[idx],
        )
    assert set(by_id) == want, (name, len(by_id), len(want))
    ports = [list(map(int, p)) for p in records["PORT"]]
    expected = Counter(
        s for s in plan if isinstance(s, str) and s not in cases.profiles
    )
    expected["arp"] += 1
    expected["poll"] += int(due >= 0 or 590000 in plan)
    assert controls == expected, (name, controls, expected)
    waits = {}
    for other, bit in cases.targets.items():
        grants = [i for i, p in enumerate(ports) if p[2] & bit]
        skip = {"arp": 1, "short6": expected["nd"]}.get(other, 0)
        timings = []
        for i in grants[skip:]:
            first = i
            while first and ports[first - 1][1] & bit and not ports[first - 1][2] & bit:
                first -= 1
            takes = sum(p[5] for p in ports[first:i])
            timings.append((ports[i][0] - ports[first][0], takes, ports[i][4]))
        waits[other] = timings
    assert sum(map(len, waits.values())) == sum(expected.values()) - expected["nd"] - 2
    return by_id, waits, len(records["WIRE"])


def row(name, values):
    delay, cap, pin, commit = zip(*values, strict=True)
    cap = [v for v in cap if v is not None]
    pin = [v for v in pin if v is not None]
    return [
        name,
        len(delay),
        len(cap),
        int(median(delay)),
        sorted(delay)[(len(delay) * 95 - 1) // 100],
        max(delay),
        max(commit),
        min(cap),
        max(cap),
        min(pin),
        max(pin),
    ]


def write(path, fields, rows):
    with path.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(rows)


def main(root, out):
    out.mkdir()
    latency = []
    controls = []
    all_values = defaultdict(list)
    pairs = []
    common = []
    common_old = []
    common_new = []
    changed_class = Counter()
    frames = 0
    for job in locked_jobs() if root.name == "locked" else jobs():
        name = job[0]
        before = read(root / "before", name)
        after = read(root / "after", name)
        assert after == read(root / "sfd", name), name
        old, ref, n = parse(before, job)
        new, post, m = parse(after, job)
        assert m == n
        frames += n
        for other in ref:
            for j, (a, b) in enumerate(zip(ref[other], post[other], strict=True)):
                controls.append([name, other, j, *a, *b])
                assert b[1] <= 1, (name, other, b)
        for version, values in [("before", old), ("after", new)]:
            latency.append(row(name + "-" + version, values.values()))
            all_values[version] += values.values()
        for idx in old:
            a, b = old[idx], new[idx]
            if a[1] is not None and b[1] is not None:
                common_old.append(a)
                common_new.append(b)
                common.append((b[0] - a[0], abs(b[1] - a[1]), abs(b[2] - a[2])))
            elif (a[1] is None) != (b[1] is None):
                changed_class["RATE to time" if a[1] is None else "time to RATE"] += 1
        if "-0-96" in name:
            assert new == old
        delta = [new[idx][0] - old[idx][0] for idx in old]
        pairs.append(
            [
                name,
                len(delta),
                min(delta),
                median(delta),
                max(delta),
                sum(d != 0 for d in delta),
            ]
        )
    for version, values in all_values.items():
        latency.append(row(version, values))
        print("all", latency[-1])
    for version, values in [
        ("paired_before", common_old),
        ("paired_after", common_new),
    ]:
        latency.append(row(version, values))
        assert max(max(abs(x[1]), abs(x[2])) for x in values) < 100
        print(latency[-1])
    print("changed response classes", dict(changed_class))
    delays, captures, pins = zip(*common, strict=True)
    print(
        "common latency min max, max absolute change in T3 error (capture, pin) ns",
        min(delays),
        max(delays),
        round(max(captures), 3),
        round(max(pins), 3),
    )
    print(
        "identical candidate profiles",
        len(pairs),
        "pairs per profile, MAC frames",
        frames,
    )
    print(
        "confirmed controls",
        len(controls),
        "granted during drain",
        sum(r[-1] for r in controls),
    )
    write(
        out / "controls.csv",
        "case port index old_ns old_takes old_mask new_ns new_takes new_mask",
        controls,
    )
    write(
        out / "latency.csv",
        "case requests timed p50_ns p95_ns max_ns max_rx_commit_ns min_t3_cap_ns max_t3_cap_ns min_t3_pin_ns max_t3_pin_ns",
        latency,
    )
    write(out / "changes.csv", "case requests min_ns median_ns max_ns changed", pairs)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
