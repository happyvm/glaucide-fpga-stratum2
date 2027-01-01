#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check per-hop SFD spacing and liveness across the stale-entry expiry."""
import csv
import hashlib
import itertools
import sys
from pathlib import Path

from run import GUARDS, PROFILES, RESUMES

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import announce, inspect

SECOND = 50_000_000
DIV = 1 << 23


def check(lines, resume):
    def events(key):
        return [s.split()[1:] for s in lines if s.startswith(key + " ")]

    def values(key):
        return [tuple(map(int, row)) for row in events(key)]

    def times(key):
        return [t for t, in values(key)]

    assert times("PAUSE") == [307_500_000, 70*SECOND]
    assert values("RESUME") == [(14*SECOND, 14, 0, 3), (resume, 1, 0, 2)]
    frames = [(int(t), bytes.fromhex(raw)) for t, raw in events("FRAME")]
    types = [inspect(raw) for _, raw in frames]
    assert types == ["NS", *list(range(4))*3, "NS", *range(4), "NS", 0, "NS"]
    ns = [t for t, raw in frames if len(raw) == 98]
    assert len({raw for _, raw in frames if len(raw) == 98}) == 1
    assert all(t % 2 == 0 for t, _ in frames)
    for begin, (end, *_) in zip(times("PAUSE"), values("RESUME"), strict=True):
        assert all(t + (len(raw)*2-15)*2 < begin or t > end for t, raw in frames)
    commits = times("COMMIT")
    assert all(c < t*20+5 for c, (t, _) in zip(commits, frames, strict=True))
    assert values("CONFIRM") == [(t+4, int(k != 2)) for k, t in enumerate(ns)]
    assert [c for c, kind in zip(commits, types, strict=True) if kind == "NS"] == [
        t*20+260 for t in times("END")
    ]
    owners = [idx for _, idx in values("REQUEST")]
    assert owners[:3] == [0, 0, 0] and owners[3] in (1, 2, 3)
    requests = [t for t, _ in values("REQUEST")]
    opened = times("OPEN")
    for req, op, done, sfd in zip(requests, opened, times("END"), ns, strict=True):
        assert req < op < done < sfd
    for i, (rx, learned, (used, stale)) in enumerate(
        zip(times("INPUT"), times("LEARN"), values("USE"), strict=True)
    ):
        assert stale == 1 and rx < learned < used
        if i < 2:
            assert ns[i] < rx
        else:
            assert times("END")[i] < rx < learned < ns[i]
    assert [t for t, age in values("AGE") if age == 128] == [6*SECOND, 12*SECOND, 76*SECOND]
    assert len(times("LEARN")) == 3
    assert 70*SECOND < requests[2] < times("LEARN")[2] < 76*SECOND < requests[3]
    assert ns[2] == resume + 42
    # The producer removes in_flight on the confirmation. The client
    # retains the mask for one more NET edge, including a coincident tick.
    confirm = ns[2] + 4
    first_free = confirm + 2
    first_tick = (first_free // DIV + 1) * DIV
    release = first_tick + 7*DIV
    assert 7*DIV < release - confirm <= 8*DIV + 2
    assert [(t, left) for t, left in values("LEFT") if confirm <= t <= release] == [
        (first_tick + i*DIV, 7-i) for i in range(8)
    ]
    assert [t for t, left in values("LEFT") if left == 8] == [t+1 for t in requests]
    ((miss, left, held),) = values("MISS")
    assert 78*SECOND <= miss < release and left > 0
    assert held == (15 if resume == 79*SECOND else 0)
    assert release <= requests[3] < release + SECOND//8
    assert opened[3] == requests[3] + 1
    # A probe requires its own stamp, even if its TX clock was stopped.
    udp = [(t, kind) for (t, _), kind in zip(frames, types, strict=True) if kind != "NS"]
    for (p, slot), (t, expected), (stamp, hits) in zip(
        values("POLL"), udp, values("STAMP"), strict=True
    ):
        assert slot == expected and hits == 1 << slot and p < t < stamp
    assert values("PENDING")[-1][1] == 0
    skipped, = times("SKIPPED")
    assert 0 < skipped < ns[3] and skipped % 8 == 0
    gap = (ns[3] - ns[2])*20
    assert all((b-a)*20 >= 1_000_000_000 for a, b in itertools.pairwise(ns))
    assert 1_000_000_000 <= gap < 2_000_000_000
    return (
        requests[2], times("LEARN")[2], miss, confirm, release,
        requests[3], owners[3], opened[3], ns[2]*20+5, ns[3]*20+5, gap, "OK", skipped
    )


def comparable(lines):
    # The free-running random generator is not advanced across time skips.
    # Check every checksum above before excluding the variable UDP source
    # port, UDP checksum, nonce fraction and FCS from cross-guard comparison.
    for line in lines:
        if line.startswith("SKIPPED "):
            continue
        if line.startswith("FRAME "):
            _, t, raw = line.split()
            data = bytes.fromhex(raw)
            if len(data) == 122:
                yield (t, data[:62], data[64:68], data[70:114])
                continue
        yield line


def main(work):
    assert (work / "na.bin").read_bytes() == announce(False)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow((
        "profile", "top_sha256", "configured_sha256", "guard_net", "resume_tx_ns",
        "request3_net", "learn3_net", "miss_net", "confirm3_net", "release_net",
        "request4_net", "owner4", "open4_net", "sfd3_ns", "sfd4_ns",
        "gap_ns", "spacing_1s", "skipped_net_cycles",
    ))
    baseline = {}
    for profile in PROFILES:
        directory = work / profile
        original, configured = (directory / "digests").read_text().splitlines()
        assert hashlib.sha256((directory / "test.v").read_bytes()).hexdigest() == configured
        for guard in GUARDS:
            for resume in RESUMES:
                lines = (directory / f"{resume}-{guard}.log").read_text().splitlines()
                row = check(lines, resume)
                normalized = list(comparable(lines))
                assert baseline.setdefault(resume, normalized) == normalized
                writer.writerow((profile, original, configured, guard, resume*20+5, *row))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    main(Path(sys.argv[1]))
