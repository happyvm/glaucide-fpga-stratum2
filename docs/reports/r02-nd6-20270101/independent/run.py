#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay independent ND resolutions for one gateway on the local MII top."""

import argparse
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HDL = ROOT / "rtl/hdl"
sys.path.insert(0, str(HERE.parent / "mii"))
from frames import announce, inspect

SECOND = 50_000_000
# Slots, stagger the regular polls by delaying all but the first fourth
# poll, and absolute NET cycle when the final TX suspension ends.
CASES = (
    (1, 0, 310_000_000),
    (4, 0, 310_000_000),
    (2, 1, 3_950_000_000),
    (4, 1, 3_510_000_000),
    (4, 1, 3_845_000_000),
    (4, 1, 3_850_000_000),
    (4, 1, 3_850_000_052),
    (4, 1, 3_850_000_054),
    (4, 1, 3_850_000_056),
    (4, 1, 3_850_000_100),
    (4, 1, 3_890_000_000),
    (4, 1, 3_950_000_000),
)
COLUMNS = [
    "profile",
    "sha256",
    "slots",
    "stagger",
    "resume_net",
    "owner_a",
    "owner_b",
    "admit_a_net",
    "open_a_net",
    "learn_net",
    "use_net",
    "expire_net",
    "admit_b_net",
    "pending_at_b",
    "b_queued_before_sfd",
    "open_b_net",
    "sfd_a_net",
    "confirm_a_net",
    "sfd_b_net",
    "confirm_b_net",
    "gap_ns",
    "spacing_1s",
    "poll_count",
    "poll_slots",
    "sfd_polls_net",
    "elapsed_net",
    "skipped_net",
]


def check(log, case, guarded=False):
    slots, stagger, resume = case[:3]
    extra = case[3] if len(case) > 3 else 0

    def records(key):
        return [s.split()[1:] for s in log.splitlines() if s.startswith(key + " ")]

    def rows(key):
        return [tuple(map(int, row)) for row in records(key)]

    def times(key):
        return [r[0] for r in rows(key)]

    ((count, polls, elapsed, skipped),) = rows("SUMMARY")
    assert count == (4 if stagger else 2) + extra and 0 < skipped < elapsed
    assert times("STOP") == ([307_500_000, (70 + extra) * SECOND] if stagger else [20])
    assert times("RESUME") == ([14 * SECOND, resume] if stagger else [resume])
    assert [r[1] for r in rows("INPUT")] == [0] * (count - 2 - extra) + [1]
    assert [r[1:] for r in rows("LEARN")] == [(0, 0)] * (count - 2 - extra) + [(1, 0)]
    assert [r[1] for r in rows("CONFIRM")] == [1] * (count - 2) + [0, 1]

    # Reconstruct the two launches from *complete* MII frames. The common
    # checker includes target, hop limit, link-layer addresses, checksums and FCS.
    frames = [(int(t), inspect(bytes.fromhex(raw))) for t, raw in records("FRAME")]
    ns = [t for t, kind in frames if kind == "NS"]
    udp = [(t, kind) for t, kind in frames if kind != "NS"]
    assert len(udp) == len(rows("STAMP")) == len(rows("POLL")) == polls
    poll_slots = [slot for _, slot in udp]
    expected = list(range(slots))
    assert poll_slots == (expected * 4 + [0] if stagger else expected)
    for (t, slot), (p, ix, _), (c, peer, _) in zip(
        udp, rows("POLL"), rows("STAMP"), strict=True
    ):
        assert slot == ix == peer and p < t < c
    assert len(ns) == len(times("END")) == len(times("CONFIRM")) == count
    assert len(rows("QUEUED")) == len(times("OPEN")) == count - extra
    assert len(times("RETRY")) == extra
    for q, o in zip(times("QUEUED"), times("OPEN"), strict=True):
        assert q < o
    for o, e, t, c in zip(
        sorted(times("OPEN") + times("RETRY")), times("END"), ns, times("CONFIRM"), strict=True
    ):
        assert o < e < t < c
    for i, retry in enumerate(times("RETRY"), start=count - extra - 2):
        assert retry >= times("CONFIRM")[i] + (1 << 26)
        assert ns[i + 1] - ns[i] >= SECOND
    assert all(t < r for t, r in zip(ns[:count - extra - 2], times("INPUT")[:-1], strict=True))
    assert len(times("USE")) == count - extra - 1
    expiry = [t for t, valid, age in rows("CACHE") if not valid and age == 128]
    assert [t for t, valid, age in rows("CACHE") if valid and not age] == [
        t + 2 for t in times("LEARN")
    ]
    assert expiry == [(t // SECOND + 6) * SECOND for t in times("USE")]

    # Two distinct accepted commands. The first is answered while the
    # preamble is still held; the final command remains unanswered.
    (a, ix, ta, _, _), (b, iy, tb, pending, blocked) = rows("QUEUED")[-2:]
    oa, ob = times("OPEN")[-2:]
    sa, sb = ns[-2:]
    ca, cb = times("CONFIRM")[-2:]
    learn, use = times("LEARN")[-1], times("USE")[-1]
    assert oa < learn < use < resume < sa < ca < ob < sb < cb
    assert use < expiry[-1] < b < ob
    assert blocked == int(b < ca)
    assert ob >= max(ca, b) + 1
    assert ix == 0
    assert [kind for t, kind in udp if sa < t < sb] == ([0] if stagger else expected)
    _, _, waiting, mature, depth, _ = rows("RESUME")[-1]
    if stagger:
        assert (waiting, mature, depth) == (1, 0, 2)
        assert iy != ix and ta == 4484
        # Probe B still becomes due at the original tick, even when
        # admission must be retried while the shared guard is held.
        assert tb >= 4992 if guarded else tb == 4992
        assert rows("RESUME")[0][2:5] == ((1 << slots) - 2, 0, slots - 1)
        assert rows("STAMP")[3 * slots][2] == ta - 4096
        assert rows("STAMP")[3 * slots + iy][2] == 4992 - 4096
    else:
        assert (waiting, mature, depth) == ((1 << slots) - 1, 0, slots + 1)
        assert tb - rows("STAMP")[iy][2] == 128 and pending == 0
    gap = (sb - sa) * 20
    if guarded:
        assert len(rows("MISS")) == 1
        ((miss, first_due),) = rows("MISS")
        assert first_due == (4992 if stagger else 524)
        # Last reload is one NET clock after the synchronized return.
        # The eighth subsequent divider wrap releases the guard.
        end = ((ca + 2) // (1 << 23) + 8) * (1 << 23)
        assert not blocked and b >= end and gap >= 1_000_000_000
        assert expiry[-1] < miss <= b
        assert b - max(end, miss) <= 2 * 781_250 + 256
    return [
        *case,
        ix,
        iy,
        a,
        oa,
        learn,
        use,
        expiry[-1],
        b,
        pending,
        int(b < sa),
        ob,
        sa,
        ca,
        sb,
        cb,
        gap,
        "OK" if gap >= 1_000_000_000 else "BELOW",
        polls,
        " ".join(map(str, poll_slots)),
        " ".join(str(t) for t, _ in udp),
        elapsed,
        skipped,
    ]


def simulate(top, workers, guarded=False, retries=False):
    with tempfile.TemporaryDirectory(dir=ROOT / "out") as name:
        work = Path(name)
        (work / "na.hex").write_text(announce(False).hex(" ") + "\n")
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                *(["-DGUARDED"] if guarded else []),
                "-s",
                "nd6_tb",
                "-o",
                "sim",
                HERE / "pair.sv",
                top,
                *(
                    HDL / f"arty_debug_{k}.v"
                    for k in ("load", "sfd", "peers", "samples", "uart")
                ),
            ],
            cwd=work,
            env=dict(os.environ, TMPDIR=name),
            check=True,
            timeout=90,
        )

        def run(case):
            active, warm, resume = case[:3]
            p = subprocess.run(
                [
                    "vvp",
                    "sim",
                    f"+active={active}",
                    f"+warm={warm}",
                    f"+extra={case[3] if retries else 0}",
                    f"+resume={resume}",
                ],
                cwd=work,
                text=True,
                capture_output=True,
                timeout=480,
                check=False,
            )
            try:
                p.check_returncode()
                return check(p.stdout, case, guarded)
            except (AssertionError, ValueError, subprocess.CalledProcessError):
                print(f"{case}\n{p.stdout}{p.stderr}", file=sys.stderr)
                raise

        with ThreadPoolExecutor(max_workers=workers) as pool:
            cases = [(4, 1, 79 * SECOND, n) for n in (1, 2)] if retries else CASES
            return list(pool.map(run, cases))


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compact", type=Path)
    parser.add_argument("sfd", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--guarded", action="store_true", help="check the SFD guard and release")
    parser.add_argument("--retries", action="store_true", help="learn before SFD on attempts 2 and 3")
    args = parser.parse_args()
    if args.retries and not args.guarded:
        parser.error("--retries needs --guarded")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS[:5] + ["retries"] + COLUMNS[5:] if args.retries else COLUMNS)
    profiles = (("compact", args.compact), ("sfd", args.sfd))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [
            pool.submit(simulate, top.resolve(), args.workers, args.guarded, args.retries) for _, top in profiles
        ]
    assert results[0].result() == results[1].result()
    for (name, top), result in zip(profiles, results, strict=True):
        rows_out = result.result()
        digest = hashlib.sha256(top.read_bytes()).hexdigest()
        writer.writerows([name, digest, *row] for row in rows_out)


if __name__ == "__main__":
    main()
