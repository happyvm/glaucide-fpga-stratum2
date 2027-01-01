#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that guarding the gateway leaves another IPv6 target independent."""

import argparse
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
from ipaddress import IPv6Address
from pathlib import Path
from zlib import crc32

HERE = Path(__file__).resolve().parent
HDL = HERE.parents[4] / "rtl/hdl"
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import LEAD, LINK, LOCAL, announce, checksum, inspect

DIV = 1 << 23
RESUMES = (15_000_000, 3 * DIV - 144)


def check_direct(raw):
    """The common decoder checks gateway NS and UDP. This NS is for fe80::42."""
    assert raw[:8] == LEAD
    assert raw[-4:] == crc32(raw[8:-4]).to_bytes(4, "little")
    assert raw[8:22] == bytes.fromhex("3333ff000042") + LOCAL + b"\x86\xdd"
    header, body = raw[22:62], raw[62:-4]
    group = IPv6Address("ff02::1:ff00:42").packed
    assert header[0] >> 4 == 6 and header[4:8] == bytes((0, 32, 58, 255))
    assert header[8:] == LINK + group
    assert checksum(LINK, group, 58, body) == 0
    assert body[:2] == bytes((135, 0)) and body[4:8] == bytes(4)
    assert body[8:] == IPv6Address("fe80::42").packed + bytes((1, 1)) + LOCAL


def check(log, resume):
    def records(key):
        return [s.split()[1:] for s in log.splitlines() if s.startswith(key + " ")]

    def rows(key):
        return [tuple(map(int, row)) for row in records(key)]

    (sa, raw_a), (sp, raw_poll), (sb, raw_b) = (
        (int(t), bytes.fromhex(raw)) for t, raw in records("FRAME")
    )
    assert inspect(raw_a) == "NS"
    assert inspect(raw_poll) == 0
    check_direct(raw_b)

    ((na, stopped),) = rows("INPUT")
    ((learn, flight, solicited),) = rows("LEARN")
    ((use,),) = rows("USE")
    ((poll, slot, _),) = rows("POLL")
    ((stamp, peer, _),) = rows("STAMP")
    (qa, *first), (qb, *second) = rows("QUEUED")
    (oa,), (ob,) = rows("OPEN")
    (ea,), (eb,) = rows("END")
    ca, cb = sa + 4, sb + 4
    assert rows("STOP") == [(20,)] and rows("RESUME") == [(resume, 122, 1, 0, 2, 2)]
    assert rows("CACHE") == [(learn + 2, 1, 0)]
    assert (stopped, flight, solicited, slot, peer) == (1, 1, 0, 0, 0)
    assert first == [0, 0, 0, 0] and second == [1, 16, 1, 1]
    assert 20 < qa < oa < ea < na < learn < use < poll < qb < resume
    assert resume < sa < ca < ob < eb < sp < stamp < sb < cb
    assert rows("CONFIRM") == [(ca, 0), (cb, 1)] and ob == ca + 1

    # A remains held after its early success and the enqueue of B. Around
    # the divider carry the free counter decreases on either side of the swap.
    split = resume > 2 * DIV
    ticks = [(DIV, 1, 8, 0)]
    if split:
        ticks.extend([(2 * DIV, 1, 8, 7), (3 * DIV, 2, 7, 8)])
    assert rows("TICK") == ticks
    assert rows("HELD") == [
        (qa, 0, 0, 0, 0),
        (qb, 0, 1, 8, 0),
        (ca, 2, 1, 8, 7 if split else 8),
        (cb, 2, 2, 7 if split else 8, 8),
    ]
    ((ns, udp, elapsed, skipped),) = rows("SUMMARY")
    assert (ns, udp) == (2, 1) and 0 < skipped < resume < cb < elapsed
    # MII at 100 Mbit/s, including the two 12-byte inter-frame gaps.
    gap = (sb - sa) * 20
    assert gap == (len(raw_a) + len(raw_poll) + 24) * 80 < 1_000_000_000
    return [resume, qa, learn, qb, sa, ca, ob, sp, sb, cb, gap, skipped]


def simulate(top, work):
    with tempfile.TemporaryDirectory(dir=work) as folder:
        (Path(folder) / "na.hex").write_text(announce(False).hex(" ") + "\n")
        subprocess.run(
            [
                "iverilog", "-g2012", "-s", "nd6_tb", "-o", "sim", HERE / "pair.sv", top,
                *(HDL / f"arty_debug_{k}.v" for k in ("load", "sfd", "peers", "samples", "uart")),
            ],
            cwd=folder, env=dict(os.environ, TMPDIR=folder), timeout=90, check=True,
        )
        results = []
        for resume in RESUMES:
            p = subprocess.run(
                ["vvp", "sim", f"+resume={resume}"], cwd=folder, text=True,
                stdout=subprocess.PIPE, timeout=90, check=False,
            )
            try:
                p.check_returncode()
                results.append(check(p.stdout, resume))
            except (subprocess.CalledProcessError, ValueError, AssertionError):
                print(p.stdout, file=sys.stderr)
                raise
        return results


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow([
        "profile", "sha256", "resume_net", "admit_a_net", "learn_a_net", "admit_b_net",
        "sfd_a_net", "confirm_a_net", "open_b_net", "sfd_poll_net", "sfd_b_net",
        "confirm_b_net", "gap_ns", "skipped_net",
    ])
    baseline = None
    for name, directory in (("compact", "rtl"), ("sfd", "synth/rtl")):
        top = (args.profiles / directory / "arty_top.v").resolve()
        output = simulate(top, args.work.resolve())
        if baseline is None:
            baseline = output
        assert baseline == output
        digest = hashlib.sha256(top.read_bytes()).hexdigest()
        writer.writerows([name, digest, *row] for row in output)


if __name__ == "__main__":
    main()
