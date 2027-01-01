#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Derive nominal service from the bounded Ethernet work, no packet rate assumed."""

import csv
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parent / "s01-passage-20270101/budget.py"))
WIRE, BRIDGE, MASK = (prior[k] for k in ("WIRE", "BRIDGE", "MASK"))
# A feedback allowance charged again even if already counted at the MAC.
RETURN = 20 * 40 + 100 + 90
TIMEOUT = (1 << 19) * 40
SERVER = 146 * 16384 * 20
POLL = MASK + 6 * 20
CLEAN = 337
GUARD = 15617175 - 96 * 40
# Three combined descriptor positions, one possible competing IP grant,
# then our own. Up to 3 Ethernet grants per head and one publication.
IN_IP = prior["ip"](3, 0)
AT_PORT = prior["ip"](3 + 1 + 1, 2)
assert (IN_IP, AT_PORT) == (12, 22)


def network(limit, arp=False):
    # Start just after the header grant (ARP, control) or when utXr
    # becomes visible (UDP). Give back one NET cycle at the end.
    frames = limit + 5
    h = limit + 5  # count later launches, but never their words before our end
    heads = h + 2
    grants = h + 6
    udp = grants + 2
    busy = 88 + 30 + 1044 * 8 + 86 * 40 + frames * 3076
    idle = prior["SKIP"] + frames * (380 + 1) + (h + 5) + 3 * h
    idle += heads + grants + heads + grants + udp
    if not arp:
        idle += 370 * (grants + 2) + prior["late"] * grants
    return (busy + idle + 1) * 40 + 20


ARP = network(0, True)
IP = network(IN_IP)
UDP = network(AT_PORT)
# One older publisher at most. Eight fronts to reach publication if
# collecting its last two words. Sixty-four for the new client packet.
PROBE = 8 * 20 + UDP + 64 * 20 + UDP
REPLY = CLEAN * 20 + UDP


def intervals():
    yield "arp_grant", ARP, 64
    yield "control_ip_grant", IP, 64
    yield "udp_published", UDP, 94
    yield "poll4_udp_grant", PROBE, 94
    yield "poll4_word40", 7 * 20 + UDP, 94
    for name, length in (("4", 94), ("4_signed", 114), ("6", 114), ("6_signed", 134)):
        yield "reply" + name + "_route", REPLY, length
        yield "reply" + name + "_last", 7 * 20 + UDP, length


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with (HERE.parent / "s01-service-20270101/bounds.csv").open() as h:
        prev = {row["flow"]: row for row in csv.DictReader(h)}
    assert set(prev) == {name for name, _, _ in intervals()} | {"poll_signed_word40"}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "flow",
            "net_ns",
            "commit_ns",
            "sfd_ns",
            "fcs_ns",
            "old_fcs_ns",
            "feedback_ns",
            "li_margin_ns",
        ]
    )
    for name, net, size in intervals():
        commit = net + BRIDGE
        fcs = commit + WIRE
        sfd = fcs - size * 80
        old = prev[name]
        assert (
            commit <= int(old["to_commit_ns"])
            and sfd <= int(old["to_sfd_ns"])
            and fcs <= int(old["to_fcs_ns"])
        )
        assert fcs + RETURN < TIMEOUT
        if name == "poll4_word40":
            assert fcs + RETURN < TIMEOUT // 2
        margin = GUARD - fcs if name.endswith("_last") else 0
        assert margin >= 0
        writer.writerow(
            [name, net, commit, sfd, fcs, old["to_fcs_ns"], fcs + RETURN, margin or ""]
        )


if __name__ == "__main__":
    check()
