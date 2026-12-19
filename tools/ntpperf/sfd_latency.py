# SPDX-License-Identifier: Apache-2.0
"""Decode the hardware SFD-to-SFD sample ring exposed by the UART exporter."""

PROFILES = ("ipv4", "ipv4_cmac", "ipv6", "ipv6_cmac")
RING_SIZE = 16
TICK_MASK = (1 << 30) - 1


def new_samples(previous, sequence, words):
    """Return (sequence, profile index, NTP ticks, microseconds), plus lost samples."""
    if len(words) != RING_SIZE:
        raise ValueError("unexpected SFD ring size")
    count = (sequence - previous) & 0xFFFFFFFF
    lost = max(0, count - RING_SIZE)
    start = (previous + lost) & 0xFFFFFFFF
    result = []
    for i in range(count - lost):
        index = (start + i) & 0xFFFFFFFF
        word = words[index % RING_SIZE]
        if not 0 <= word <= 0xFFFFFFFF:
            raise ValueError("invalid SFD sample word")
        ticks = word & TICK_MASK
        result.append(((index + 1) & 0xFFFFFFFF, word >> 30, ticks, ticks * 1_000_000 / (1 << 32)))
    return result, lost
