#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check MII captures against the retry timer, counting every NET cycle."""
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
    events = {k: [] for k in ("OPEN", "END", "LAUNCH", "RETRY", "COMMIT", "FRAME", "PAUSE")}
    for line in lines:
        tag, *args = line.split()
        events[tag].append(args)
    assert events["PAUSE"] == [[str(PAUSE), str(resume)]]
    ((opened,),) = events["OPEN"]
    ((retry, timer),) = events["RETRY"]
    first_end, last_end = [int(t) for (t,) in events["END"]]
    launch1, launch2 = [int(t) for (t,) in events["LAUNCH"]]
    assert int(opened) < first_end
    assert int(timer) == WAIT - 1
    assert int(retry) == launch1 + WAIT < last_end
    commits = [int(t) for (t,) in events["COMMIT"]]
    assert len(commits) == 2 and commits[0] < commits[1]
    assert first_end * NS_PER_NET < commits[0] < int(retry) * NS_PER_NET
    assert last_end * NS_PER_NET < commits[1]
    data = [bytes.fromhex(raw) for _, raw in events["FRAME"]]
    assert len(data) == 2 and data[0] == data[1] and len(data[0]) == 98
    for frame in data:
        assert inspect(frame) == "NS"
    sfd = [int(t) * NS_PER_NET + TX_PHASE for t, _ in events["FRAME"]]
    confirmed = [t * NS_PER_NET for t in (launch1, launch2)]
    for c, t, a in zip(commits, sfd, confirmed, strict=True):
        assert c < t < a < t + (len(data[0]) - 8) * 80
        # Fixed in this clock schedule only. Check both MII frames.
        assert a - t == 75
    assert all((t - TX_PHASE) % 40 == 0 for t in sfd)
    if resume != PAUSE:
        assert commits[0] < resume * NS_PER_NET + TX_PHASE <= sfd[0]
    gap = sfd[1] - sfd[0]
    assert gap > WAIT * NS_PER_NET >= 1_000_000_000
    return (first_end, int(retry), last_end, *commits, *sfd, *confirmed, gap,
            hashlib.sha256(data[0]).hexdigest())


def main(base):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow((
        "profile", "top_sha256", "configured_sha256", "case", "suppressed_tx_edges",
        "first_suppressed_ns", "resume_ns", "end1_net", "retry_net", "end2_net",
        "commit1_ns", "commit2_ns", "sfd1_ns", "sfd2_ns", "confirmed1_ns",
        "confirmed2_ns", "gap_ns", "frame_sha256",
    ))
    baseline = {}
    for profile in PROFILES:
        directory = base / profile
        original, configured = (directory / "digests").read_text().splitlines()
        assert hashlib.sha256((directory / "test.v").read_bytes()).hexdigest() == configured
        for case, resume in SCENARIOS.items():
            row = check(directory, case, resume)
            assert baseline.setdefault(case, row) == row
            assert baseline["normal"][0] == row[0]
            assert baseline["normal"][3] == row[3]
            assert baseline["normal"][-2:] == row[-2:]  # SFD gap and frame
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
