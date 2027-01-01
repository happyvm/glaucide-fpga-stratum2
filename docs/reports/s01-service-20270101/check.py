#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconstruct service times, MII images, withdrawals and SYS confirmations."""

import sys
from pathlib import Path

from trial import ABORT, PAUSE, POLL, REPLY, bench, packet


def require(test, *args):
    if not test:
        raise ValueError(args)


def group(i):
    if i in POLL:
        return "poll4"
    return ("arp", "control4", "reply4", "control6", "reply6")[i // 8]


def inspect(text, case, phase, targets):
    events = []
    bursts = []
    last = -1000
    for line in text.splitlines():
        if "$finish called" in line:
            continue
        tag, t, *args = line.split()
        t = int(t)
        if tag == "D":
            # bench samples the stable pins on the falling edge.
            t -= 20
            require(t % 40 == (20 + phase) % 40, "phase", phase, t)
            if t - last != 40:
                require(t - last >= 1000, "IFG")
                bursts.append((t, []))
            bursts[-1][1].append(int(args[0], 16))
            last = t
        else:
            events.append(
                (
                    tag,
                    t,
                    int(args[0], 16 if tag in ("T", "C", "S") else 10)
                    if args
                    else None,
                )
            )

    def select(*tags):
        return [v for v in events if v[0] in tags]

    def index(*tags):
        return {i: t for _, t, i in select(*tags)}

    (_, p, _), (_, u, _) = select("P", "U")
    ((_, _, full),) = select("END")
    require(full > 0 and u - p == PAUSE and bursts[0][0] > u, "pause")

    def active(t):
        return t - max(0, min(t, u) - p)

    q, a, e = index("Q"), index("I"), index("E")
    ip = index("A4", "A6")
    ids = list(range(40))
    for k in ("Q", "I", "E"):
        require(sorted(i for _, _, i in select(k)) == ids, k)
    for lane in range(5):
        seq = ids[8 * lane : 8 * lane + 8]
        for k in ("Q", "I", "E"):
            require(
                [i for _, _, i in select(k) if i // 8 == lane] == seq, "order", k, lane
            )
    for k, lanes in [("A4", (1, 2)), ("A6", (3, 4))]:
        require([i for _, _, i in select(k)] == [i for i in e if i // 8 in lanes], k)
    pre, commits = [], {}
    for i, (_, f, _), (tag, t, val) in zip(
        e, select("F"), select("C", "R"), strict=True
    ):
        mid = ip.get(i, e[i])
        require(q[i] <= a[i] <= mid <= e[i] < f < t, "order", i)
        require((tag == "R") == (i in ABORT), "rewind", i)
        if tag == "C":
            require(val == packet(i)[3], "cookie", i)
            commits[i] = t
        pre.append(
            (
                group(i),
                a[i] - q[i],
                active(mid) - active(a[i]),
                active(e[i]) - active(mid),
                active(t) - active(e[i]),
                active(t) - active(a[i]),
            )
        )
    require(commits[32] < u < commits[17], "backlog")
    if case == "step":
        ((_, jump, _),) = select("J")
        require(commits[17] < jump < a[34], "step placement", phase)
    else:
        require(not select("J"), "unexpected jump")
    expected = []
    post = []
    pins = iter(bursts)
    for i, (_, s, capture), (status, t, _) in zip(
        commits, select("S"), select("O", "B"), strict=True
    ):
        commit = commits[i]
        stale = i == 32 or (i == 17 and case == "step")
        require(commit < s < t and (status == "B") == stale, "retirement", i)
        if i == 32:
            continue
        start, nibbles = next(pins)
        sfd = start + 15 * 40
        end = start + (len(nibbles) - 1) * 40
        require(
            commit < start and 0 < s - sfd <= 30 and len(nibbles) % 2 == 0,
            "SFD",
            i,
            s - sfd,
        )
        image = packet(i, targets)[2]
        actual = bytes(
            x + 16 * y for x, y in zip(nibbles[::2], nibbles[1::2], strict=True)
        )
        if stale:
            require(actual == image[:9], "prefix", i)
            continue
        require(actual == image, "frame/FCS", i)
        expected.append((t, packet(i)[3] << 64 | capture))
        tail = (len(image) - 8) * 80
        require(
            active(end) - active(commit) <= bench.wire.BOUND_NS and end - sfd == tail,
            "service",
            i,
        )
        post.append(
            (
                group(i),
                active(sfd) - active(commit),
                active(end) - active(commit),
                active(sfd) - active(a[i]),
                active(end) - active(a[i]),
                end - a[i],
                (end - u + 39) // 40,
            )
        )
    require(next(pins, None) is None, "extra MII")
    for (done, word), (_, t, stamp) in zip(expected, select("T"), strict=True):
        require(t == done + 10 and stamp == word, "stamp", done)
    return pre, post, full, len(expected)


def main(work):
    rows = [r.split() for r in (work / "cal/0.log").read_text().splitlines()]
    targets = {
        i: t + 86
        for i, t in zip(
            [int(r[2]) for r in rows if r[0] == "E" and int(r[2]) not in ABORT],
            [int(r[2], 16) for r in rows if r[0] == "S"],
            strict=True,
        )
        if i in REPLY
    }
    print(
        "case,phase_ns,full_sys,admit,rewind,commit,hidden,prefix,fcs,stamp,max_offer_admit_wall_ns,max_admit_term_ns,max_commit_sfd_ns,max_commit_fcs_ns,max_admit_sfd_ns,max_admit_fcs_ns,max_admit_fcs_wall_ns,resume_last_fcs_tx"
    )
    pre = []
    post = []
    for case in ("pause", "step"):
        for phase in range(40):
            text = (work / case / f"{phase}.log").read_text()
            current = (
                targets
                if case == "pause"
                else {i: t + ((i not in (17, 32)) << 32) for i, t in targets.items()}
            )
            x, y, full, n = inspect(text, case, phase, current)
            if case == "step" and phase == 0:
                lines = text.splitlines()
                for tag in [
                    "T",
                    "D",
                    "B",
                    "J",
                    "S",
                    "C",
                    "F",
                    "I",
                    "Q",
                    "E",
                    "A4",
                    "A6",
                    "R",
                ]:
                    pos = next(
                        i for i, row in enumerate(lines) if row.startswith(tag + " ")
                    )
                    altered = "\n".join(lines[:pos] + lines[pos + 1 :])
                    try:
                        inspect(altered, case, phase, current)
                    except (ValueError, StopIteration):
                        continue
                    raise ValueError(f"undetected missing event {tag}")
            pre.extend(x)
            post.extend(y)
            print(
                case,
                phase,
                full,
                len(x),
                4,
                len(x) - 4,
                1,
                int(case == "step"),
                len(y),
                n,
                max(v[1] for v in x),
                max(v[-1] for v in x),
                *(max(v[i] for v in y) for i in range(1, 7)),
                sep=",",
            )
    with (work / "classes.csv").open("w") as stream:
        print(
            "class,admit,complete,max_offer_admit_wall_ns,max_admit_ip_ns,max_ip_eth_ns,max_eth_term_ns,max_admit_term_ns,max_commit_sfd_ns,max_commit_fcs_ns,max_admit_sfd_ns,max_admit_fcs_ns,max_admit_fcs_wall_ns,resume_last_fcs_tx",
            file=stream,
        )
        for k in sorted({v[0] for v in pre}):
            a = [v for v in pre if v[0] == k]
            b = [v for v in post if v[0] == k]
            print(
                k,
                len(a),
                len(b),
                *(
                    max(v[i] for v in group)
                    for group in (a, b)
                    for i in range(1, len(group[0]))
                ),
                sep=",",
                file=stream,
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
