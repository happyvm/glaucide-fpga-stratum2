#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay IPv6 next-hop changes on generated Verilog through local MII vectors."""

import argparse
import csv
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from struct import pack
from zlib import crc32

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "mii"))
from frames import (
    ALL,
    GLOBAL,
    LEAD,
    LINK,
    LOCAL,
    PEER_MAC,
    ROUTER,
    SERVERS,
    checksum,
    inspect,
)

A = PEER_MAC
B = bytes.fromhex("020000000043")
CLIENT = bytes.fromhex("20010db8009900000000000000000080")
NONCE = bytes.fromhex("0102030405060708")
# Initial S, update kind, before first lookup, number of client polls.
CASES = {
    "confirmed-move": (True, "override", False, 6),
    "provisional-move": (False, "override", False, 4),
    "confirmed-no-override": (True, "keep", True, 2),
    "provisional-no-override": (False, "keep", True, 2),
    "router-same-address": (True, "host", False, 2),
    "router-no-option": (True, "no-option", False, 2),
    "solicitation": (True, "NS", False, 2),
}


def packet(mac, eth, src, dst, proto, hop, payload):
    idx = 2 if proto == 58 else 6
    value = checksum(src, dst, proto, payload)
    payload = payload[:idx] + pack("!H", value or 65535) + payload[idx + 2:]
    header = pack("!IHBB", 6 << 28, len(payload), proto, hop) + src + dst
    body = eth + mac + b"\x86\xdd" + header + payload
    return LEAD + body + pack("<I", crc32(body))


def advertisement(mac, flags, option=True):
    dst, eth = (LINK, LOCAL) if flags & 0x40 else (ALL, bytes.fromhex("333300000001"))
    data = bytes([136, 0, 0, 0, flags, 0, 0, 0]) + ROUTER
    if option:
        data += b"\x02\x01" + mac
    return packet(mac, eth, ROUTER, dst, 58, 255, data)


def vectors(case):
    solicited, change, _, _ = CASES[case]
    updates = {
        "override": advertisement(B, 0xA0),
        "keep": advertisement(B, 0x80),
        "host": advertisement(A, 0x20),
        "no-option": advertisement(A, 0x20, False),
        "NS": packet(B, LOCAL, ROUTER, LINK, 58, 255,
                     b"\x87" + bytes(7) + LINK + b"\x01\x01" + B),
    }
    # Ordinary NTP request routed through the new Ethernet address.
    request = pack("!HHHH", 49152, 123, 56, 0) + b"\x23" + bytes(39) + NONCE
    frames = (advertisement(A, 0xE0 if solicited else 0xA0), updates[change],
              advertisement(B, 0xE0),
              packet(B, LOCAL, CLIENT, GLOBAL, 17, 64, request) if change == "override" else b"")
    return b"".join((bytes([len(raw)]) + raw).ljust(128, b"\0") for raw in frames)


def simulate(binary, work, case, margin):
    _, _, early, goal = CASES[case]
    dest = work / f"{binary.name}-{case}-{margin}"
    dest.mkdir()
    (dest / "input.hex").write_text(vectors(case).hex(" ") + "\n")
    with (dest / "events").open("w") as log:
        subprocess.run(["vvp", binary, f"+goal={goal}", f"+early={int(early)}",
                        f"+margin={margin}"], cwd=dest, stdout=log,
                       check=True, timeout=600)
    return (dest / "events").read_text()


def classify(raw):
    """Check all egress frames independently of the internal cache signals."""
    frame = raw[8:-4]
    assert raw[:8] == LEAD and raw[-4:] == pack("<I", crc32(frame))
    assert frame[6:14] == LOCAL + b"\x86\xdd"
    ip = frame[14:]
    src, dst, payload = ip[8:24], ip[24:40], ip[40:]
    assert ip[0] >> 4 == 6 and int.from_bytes(ip[4:6], "big") == len(payload)
    assert checksum(src, dst, ip[6], payload) == 0
    if ip[6] == 58:
        if payload[0] == 135:
            assert inspect(raw) == "NS"  # multicast resolution, including target and SLLA
            return "NS"
        assert frame[:6] == B and src == LINK and dst == ROUTER and ip[7] == 255
        assert payload[:2] == b"\x88\x00"
        assert payload[4:] == b"\x60\0\0\0" + LINK + b"\x02\x01" + LOCAL
        return "NA"
    assert ip[6] == 17 and src == GLOBAL and len(payload) == 56
    assert payload[4:6] == pack("!H", 56) and payload[6:8] != bytes(2)
    if (payload[8] & 7) == 4:
        assert dst == CLIENT and frame[:6] == B and payload[:4] == pack("!HH", 123, 49152)
        assert payload[8:10] == b"\xe4\x10" and payload[32:40] == NONCE
        return "server-B"
    assert dst == SERVERS[0] and payload[2:4] == pack("!H", 123) and payload[8] == 0x23
    assert frame[:6] in (A, B)
    return "A" if frame[:6] == A else "B"


COLUMNS = ("profile", "sha256", "scenario", "margin", "first_s", "update_rx_net",
           "mac_after", "stale_after", "router_after", "poll_macs", "poll_sfd_net",
           "server_reply_sfd_net", "na_reply_sfd_net", "expiry_net", "ns_sfd_net",
           "learn_b_net", "elapsed_net", "skipped_net")
SECOND = 50_000_000


def check(log, case):
    solicited, change, early, goal = CASES[case]
    moving = change == "override"
    stale = int(not solicited)

    def rows(name):
        return [line.split()[1:] for line in log.splitlines() if line.startswith(name + " ")]

    def times(name):
        return [int(row[0]) for row in rows(name)]

    ((elapsed, skipped, n_ns, polls),) = rows("SUMMARY")
    assert int(polls) == goal and int(n_ns) == 1 + moving and 0 < int(skipped) < int(elapsed)
    frames = [(int(t), classify(bytes.fromhex(raw))) for t, raw in rows("FRAME")]

    def sent(kind):
        return [t for t, k in frames if k == kind]

    macs = [k for _, k in frames if k in ("A", "B")]
    dates = [t for t, k in frames if k in ("A", "B")]
    assert macs == ["A"] * (goal - moving) + ["B"] * moving
    assert len(sent("server-B")) == int(moving) and len(sent("NA")) == int(change == "NS")
    assert len(sent("NS")) == int(n_ns)
    assert all(t < ack < t + 10 for t, ack in zip(sent("NS"), times("ACK"), strict=True))
    assert all(t < stamp < t + 500 for t, stamp in zip(dates, times("STAMP"), strict=True))
    checks = [[int(v) for v in row] for row in rows("RX")]
    update = checks[1][0]
    assert checks[1][1:] == [int(change != "NS"), 0, 0, int(change == "NS"),
                             int(change != "no-option")]
    assert (update < dates[0]) == early and dates[0] < dates[1] and update < dates[1]
    assert [r[1:] for r in checks[:1] + checks[2:]] == [[1, 1, 1, 0, 1]] * (1 + moving)
    learn = [r[0] for r in checks if r[3]]
    assert times("WRITE") == [t + 1 for t in learn]
    assert [r[1] for r in rows("INPUT")] == (["0", "1", "3", "2"] if moving else ["0", "1"])
    after = rows("AFTER")[1]
    assert after[1:] == ["1", "122" if stale and not early else "0", A.hex(),
                         str(stale * early), "1"]
    cache = rows("CACHE")
    assert cache[0] == [str(learn[0] + 2), "1", "0", A.hex(), str(stale), "1"]
    lookups = rows("LOOK")
    assert [v[3] for v in lookups if v[1] == "1"] == [(A if k == "A" else B).hex() for k in macs]
    assert sum(v[1] == "0" for v in lookups) == 1 + moving
    assert lookups[1][-1] == str(stale)
    expiry = ""
    if moving:
        expiry = SECOND * (128 if solicited else 6)
        assert cache[1:] == [[str(expiry), "0", "128", A.hex(), "0", "1"],
                             [str(learn[1] + 2), "1", "0", B.hex(), "0", "1"]]
        assert update < sent("server-B")[0] < dates[1]
        assert dates[-2] < expiry < int(lookups[-2][0]) < sent("NS")[1] < learn[1] < dates[-1]
    else:
        assert len(cache) == 1
        if change == "NS":
            assert update < sent("NA")[0] < dates[1]
    return (int(solicited), update, *after[3:], "".join(macs), " ".join(map(str, dates)),
            *[str(ts[0]) if ts else "" for ts in (sent("server-B"), sent("NA"))],
            expiry, " ".join(map(str, sent("NS"))), learn[1] if moving else "", elapsed, skipped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("work", type=Path, help="empty temporary directory below out/")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--recheck", action="store_true", help="reuse previous local simulator logs")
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
            subprocess.run(["iverilog", "-g2012", "-s", "cache_tb", "-o", work / name,
                            HERE / "cache.sv", top,
                            *(ROOT / f"rtl/hdl/arty_debug_{k}.v"
                              for k in ("load", "sfd", "peers", "samples", "uart"))],
                           check=True, timeout=90)
            (work / f"{name}.sha256").write_text(digests[name])
        else:
            assert (work / f"{name}.sha256").read_text() == digests[name]

    def run(job):
        case, margin, name = job
        if args.recheck:
            directory = work / f"{name}-{case}-{margin}"
            assert bytes.fromhex((directory / "input.hex").read_text()) == vectors(case)
            log = (directory / "events").read_text()
        else:
            log = simulate(work / name, work, case, margin)
        return check(log, case)

    jobs = [(case, margin, name) for case, (_, change, _, _) in CASES.items()
            for margin in ((40, 64) if change == "override" else (40,)) for name in digests]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    reference = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for (case, margin, name), row in zip(jobs, pool.map(run, jobs), strict=True):
            assert reference.setdefault(case, row[:-1]) == row[:-1]
            writer.writerow((name, digests[name], case, margin, *row))


if __name__ == "__main__":
    main()
