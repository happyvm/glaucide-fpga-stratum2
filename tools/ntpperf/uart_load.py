#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Convert the Arty load-test UART snapshots to per-snapshot CSV deltas."""
import argparse
import csv
import re
import sys


COUNTERS = (
    "rx_end", "fcs_error", "arp", "icmp4", "icmp6", "ntp4_in", "ntp6_in",
    "ntp_meta_out", "tx_enqueued", "tx_wait_cycles", "arp_hit", "arp_miss",
    "upstream_poll", "upstream_reply", "upstream_sample", "upstream_miss",
    "mii_rx_sfd", "mii_tx_sfd", "mii_tx_underrun", "ntp_time", "ntp_rate",
    "ntp_unsynced",
)
SNAPSHOT = re.compile(
    rf"^(?:(?P<stamp>.*?)\s+)?D (?P<phy>[0-7])"
    rf"(?P<words>(?: [0-9a-fA-F]{{8}}){{{len(COUNTERS) + 1}}})$"
)


def decode(lines, output):
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("timestamp", "phy", "synced", "flags", *COUNTERS))
    previous = None
    for line in lines:
        match = SNAPSHOT.fullmatch(line.strip())
        if match is None:
            continue
        *counts, flags = (int(word, 16) for word in match["words"].split())
        if previous is not None:
            delta = [(new - old) % (1 << 32) for old, new in zip(previous, counts)]
            writer.writerow(
                (match["stamp"] or "", match["phy"], (flags >> 20) & 1,
                 f"{flags:08X}", *delta)
            )
        previous = counts

    return previous is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", type=argparse.FileType("r", encoding="utf-8-sig"),
                        default=sys.stdin, help="UART log for a single boot (default: stdin)")
    args = parser.parse_args()
    if not decode(args.log, sys.stdout):
        parser.exit(1, "No load-test UART snapshots found\n")


if __name__ == "__main__":
    main()
