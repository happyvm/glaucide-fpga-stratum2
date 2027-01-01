#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all time slots, both phase endpoints, and the conditional work budget."""

import runpy
from pathlib import Path

prior = runpy.run_path(
    str(Path(__file__).resolve().parent.parent / "s01-mixed-20270101/windows.py")
)
net = prior["WINDOW"]
tx = net // 2
previous = 27
four = prior["FOUR"]
unread = 1024 - 379 - 1
# A partial frame can end on the first word, then at most once per 16 words.
bytes_min = 4 * unread - 3 * ((unread + 15) // 16)
# At most 14 bytes outside the store and not yet accepted by the MAC.
takes = bytes_min - 14
startup = 270 + 40 * (20 + 88 + 3 + 3)
assert startup < 6400
assert 164000 + 200 < (takes - 1) * 80
print(
    "unread, bytes, minimum MAC accepts, minimum span (ns), startup ceiling (ns)",
    unread,
    bytes_min,
    takes,
    (takes - 1) * 80,
    startup,
)
# k has a TX edge in [40*k,40*k+40) ns. Account even for the open upper
# endpoint. The same template is translated by any number of windows.
positions = set()
for k in range(tx):
    local = 2 * k - 320 if k >= tx // 2 else 8193 + 2 * k
    position = local if k >= tx // 2 else local - net
    assert 0 <= local < net and local not in positions
    positions.add(local)
    lag = 40 * k - 20 * position
    assert 6400 <= lag and lag + 40 <= 164000
assert len(positions) == 8192 and min(positions) - 3 == 7869
print(
    "distinct slots, earliest FCS, earliest arbiter NET offset",
    len(positions),
    min(positions),
    min(positions) - 3,
)


# Each previously granted frame can charge a header and one FCS transition
# in addition to the actual emitted words. Include both partial boundaries.
def cost(n):
    return (n + 3) // 4 + 2


fixed = prior["INITIAL"] + tx // 2 + previous * cost(1518)
slack = tx - prior["ARRIVAL"] - sum(map(cost, four))
assert (fixed, slack) == (109372, 836)
print("required late missing header/payload cycles >=", slack, "* N -", fixed)
for b in (0, 64, 128, 208):
    q = (fixed + previous * b) // (slack - len(four) * b)
    assert slack * q <= fixed + b * (previous + len(four) * q)
    assert slack * (q + 1) > fixed + b * (previous + len(four) * (q + 1))
    print(
        "hypothetical missing budget per frame",
        b,
        "first excluded number of complete refusals",
        q + 1,
    )
