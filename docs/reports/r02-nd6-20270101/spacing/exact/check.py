#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check MII captures and commit times from unaccelerated Verilator runs."""
import csv
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import inspect

WAIT = 1 << 26
PAUSE = 16
NS_PER_NET = 20
TX_PHASE = 5
PROFILES = ("compact", "sfd")
SCENARIOS = {
    "normal": PAUSE,
    "equal": 17_108_938,
    "short": 17_108_940,
    "paused": WAIT + 512,
}


def check(directory, case, resume):
    lines = (directory / (case + ".log")).read_text().splitlines()
    events = {k: [] for k in ("OPEN", "END", "RETRY", "COMMIT", "FRAME", "PAUSE")}
    for line in lines:
        tag, *args = line.split()
        events[tag].append(args)
    assert events["PAUSE"] == [[str(PAUSE), str(resume)]]
    ((opened,),) = events["OPEN"]
    ((retry, timer),) = events["RETRY"]
    first_end, last_end = [int(t) for (t,) in events["END"]]
    assert int(opened) < first_end
    assert int(timer) == WAIT - 1
    assert int(retry) == first_end + WAIT < last_end
    commits = [int(t) for (t,) in events["COMMIT"]]
    assert len(commits) == 2 and commits[0] < commits[1]
    assert first_end * NS_PER_NET < commits[0] < int(retry) * NS_PER_NET
    assert last_end * NS_PER_NET < commits[1]
    data = [bytes.fromhex(raw) for _, raw in events["FRAME"]]
    assert len(data) == 2 and data[0] == data[1] and len(data[0]) == 98
    for frame in data:
        assert inspect(frame) == "NS"
    sfd = [int(t) * NS_PER_NET + TX_PHASE for t, _ in events["FRAME"]]
    assert all(c < t for c, t in zip(commits, sfd, strict=True))
    assert all((t - TX_PHASE) % 40 == 0 for t in sfd)
    if resume != PAUSE:
        assert commits[0] < resume * NS_PER_NET + TX_PHASE <= sfd[0]
    if case == "paused":
        assert commits[1] < resume * NS_PER_NET + TX_PHASE
    else:
        assert sfd[0] < commits[1]
    gap = sfd[1] - sfd[0]
    assert gap >= (len(data[0]) + 12) * 80  # frame with preamble plus 96 bit-times
    if case == "normal":
        assert gap > 1_000_000_000
    elif case == "equal":
        assert gap == 1_000_000_000
    elif case == "short":
        assert gap == 1_000_000_000 - 40
    else:
        assert gap < 1_000_000_000
    return (first_end, int(retry), last_end, *commits, *sfd, gap,
            hashlib.sha256(data[0]).hexdigest())


def main(base):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow((
        "profile", "top_sha256", "configured_sha256", "case", "suppressed_tx_edges",
        "first_suppressed_ns", "resume_ns", "end1_net", "retry_net", "end2_net",
        "commit1_ns", "commit2_ns", "sfd1_ns", "sfd2_ns", "gap_ns", "frame_sha256",
    ))
    baseline = {}
    for profile in PROFILES:
        directory = base / profile
        original, configured = (directory / "digests").read_text().splitlines()
        assert hashlib.sha256((directory / "test.v").read_bytes()).hexdigest() == configured
        for case, resume in SCENARIOS.items():
            row = check(directory, case, resume)
            assert baseline.setdefault(case, row) == row
            assert baseline["normal"][:5] == row[:5]
            assert baseline["normal"][-1] == row[-1]
            count = (resume - PAUSE) // 2
            writer.writerow((
                profile, original, configured, case, count,
                PAUSE * NS_PER_NET + TX_PHASE if count else "",
                resume * NS_PER_NET + TX_PHASE if count else "", *row,
            ))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    main(Path(sys.argv[1]))
