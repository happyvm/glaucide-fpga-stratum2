#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Convert the Arty load-test UART snapshots to per-snapshot CSV deltas."""
import argparse
import csv
import math
import re
import sys


COUNTERS = (
    "rx_end", "fcs_error", "arp", "icmp4", "icmp6", "ntp4_in", "ntp6_in",
    "ntp_meta_out", "tx_enqueued", "tx_wait_cycles", "arp_hit", "arp_miss",
    "upstream_poll", "upstream_reply", "upstream_sample", "upstream_miss",
    "mii_rx_sfd", "mii_tx_sfd", "mii_tx_underrun", "ntp_time", "ntp_rate",
    "ntp_unsynced",
)
XLEAVE = ("xleave_hit", "xleave_fallback", "xleave_eviction", "xleave_expired")
REJECTS = ("upstream_rx_reject", "upstream_cmac_reject", "upstream_candidate_reject",
           "upstream_stamp_reject", "upstream_late_reject", "upstream_unusable")
RECORDS = (
    ("raw", ("offset", "delay")),
    ("filtered", ("offset", "delay", "jitter")),
    ("servo", ("offset", "jitter")),
)
SEQ_MASK = (1 << 28) - 1
OLD_WORDS = len(COUNTERS) + 1
NEW_WORDS = OLD_WORDS + len(XLEAVE) + sum(1 + 2 * len(values) for _, values in RECORDS)
PEER_WORDS = 9
DIAG_WORDS = NEW_WORDS + len(REJECTS) + PEER_WORDS
SFD_SAMPLES = 16
SFD_WORDS = DIAG_WORDS + 2 + SFD_SAMPLES
SNAPSHOT = re.compile(
    r"^(?:(?P<stamp>.*?)\s+)?D (?P<phy>[0-7])"
    rf"(?P<words>(?: [0-9a-fA-F]{{8}}){{{OLD_WORDS}}}(?:(?: [0-9a-fA-F]{{8}}){{{NEW_WORDS-OLD_WORDS}}}(?:(?: [0-9a-fA-F]{{8}}){{{DIAG_WORDS-NEW_WORDS}}}(?:(?: [0-9a-fA-F]{{8}}){{{SFD_WORDS-DIAG_WORDS}}})?)?)?)$"
)


def measurement_fields():
    for stage, values in RECORDS:
        for field in ("new", "epoch", "valid", "peer", *(f"{v}_ns" for v in values)):
            yield f"{stage}_{field}"


def diagnostic_fields():
    for peer in range(4):
        for field in ("epoch", "valid", "reach", "stratum", "leap", "age_seconds"):
            yield f"peer{peer}_{field}"
    yield from ("selected_epoch", "selected_valid", "selected_peer")


def decode_peers(data):
    result = {}
    for peer in range(4):
        word, age = next(data), next(data)
        values = (word >> 19 & 1, word >> 18 & 1, word >> 10 & 255,
                  word >> 2 & 255, word & 3, None if age == 0xffffffff else age)
        for field, value in zip(("epoch", "valid", "reach", "stratum", "leap", "age_seconds"), values):
            result[f"peer{peer}_{field}"] = value
    selected = next(data)
    result.update(selected_epoch=selected >> 3 & 1, selected_valid=selected >> 2 & 1,
                  selected_peer=selected & 3)
    return result


def snapshots(lines):
    size = None
    for line in lines:
        match = SNAPSHOT.fullmatch(line.strip())
        if match is None:
            continue
        words = [int(word, 16) for word in match["words"].split()]
        if size is not None and size != len(words):
            raise ValueError("Mixed UART formats, use one capture per boot")
        size = len(words)
        end = len(COUNTERS) + (len(XLEAVE) if size >= NEW_WORDS else 0)
        if size >= DIAG_WORDS:
            end += len(REJECTS)
        data = iter(words[end:-1])
        samples = {}
        if size >= NEW_WORDS:
            for stage, names in RECORDS:
                header = next(data)
                sample = {"seq": header & SEQ_MASK, "epoch": header >> 31,
                          "valid": (header >> 30) & 1, "peer": (header >> 28) & 3}
                for name in names:
                    value = next(data) << 32 | next(data)
                    if name == "offset" and value >= 1 << 63:
                        value -= 1 << 64
                    sample[name] = value * 1_000_000_000 / (1 << 32)
                samples[stage] = sample
            if size >= DIAG_WORDS:
                samples["diagnostic"] = decode_peers(data)
            if size == SFD_WORDS:
                samples["sfd"] = {"seq": next(data), "invalid": next(data),
                                  "words": [next(data) for _ in range(SFD_SAMPLES)]}
        yield match["stamp"] or "", match["phy"], words[-1], words[:end], samples


def decode(lines, output, summary=False):
    writer = csv.writer(output, lineterminator="\n")
    previous = None
    series = {}
    for stamp, phy, flags, counts, samples in snapshots(lines):
        if previous is None:
            if summary and not samples:
                raise ValueError("This capture has no sample telemetry")
            if not summary:
                fields = ["timestamp", "phy", "synced", "flags", *COUNTERS]
                if samples:
                    fields.extend(XLEAVE)
                    if "diagnostic" in samples:
                        fields.extend(REJECTS)
                    fields.extend(measurement_fields())
                    if "diagnostic" in samples:
                        fields.extend(diagnostic_fields())
                    if "sfd" in samples:
                        fields.extend(["sfd_sequence", "sfd_invalid", *(f"sfd_word{i}" for i in range(SFD_SAMPLES))])
                writer.writerow(fields)
        else:
            old_counts, old_samples = previous
            delta = [(new - old) % (1 << 32) for old, new in zip(old_counts, counts)]
            row = [stamp, phy, (flags >> 20) & 1, f"{flags:08X}", *delta]
            if samples:
                for stage, names in RECORDS:
                    sample = samples[stage]
                    new = (sample["seq"] - old_samples[stage]["seq"]) & SEQ_MASK
                    row.extend([new, sample["epoch"], sample["valid"], sample["peer"]])
                    # The 1 Hz UART reports the latest transaction. Holdover
                    # snapshots and invalid selections must not bias statistics.
                    fresh = new != 0 and sample["valid"]
                    for name in names:
                        value = sample[name]
                        row.append(f"{value:.3f}" if fresh else "")
                        if summary and fresh:
                            key = (stage, sample["peer"], sample["epoch"], name)
                            series.setdefault(key, []).append(value)
            if "diagnostic" in samples:
                row.extend(samples["diagnostic"][name] for name in diagnostic_fields())
            if "sfd" in samples:
                sfd = samples["sfd"]
                row.extend([sfd["seq"], sfd["invalid"], *sfd["words"]])
            if not summary:
                writer.writerow(row)
        previous = counts, samples

    if summary and previous is not None:
        writer.writerow(("stage", "peer", "epoch", "field", "observations",
                         "min_ns", "median_ns", "p95_abs_ns", "p99_abs_ns", "max_ns"))
        for key, values in sorted(series.items()):
            ordered = sorted(values)
            absolute = sorted(map(abs, values))
            n = len(values)
            median = (ordered[(n - 1) // 2] + ordered[n // 2]) / 2
            metrics = [ordered[0], median, absolute[math.ceil(0.95 * n) - 1],
                       absolute[math.ceil(0.99 * n) - 1], ordered[-1]]
            writer.writerow((*key, n, *(f"{v:.3f}" for v in metrics)))
    return previous is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", type=argparse.FileType("r", encoding="utf-8-sig"),
                        default=sys.stdin, help="UART log for a single boot (default: stdin)")
    parser.add_argument("--summary", action="store_true",
                        help="report offset, delay and jitter percentiles by stage, peer and epoch bit")
    args = parser.parse_args()
    try:
        found = decode(args.log, sys.stdout, args.summary)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    if not found:
        parser.exit(1, "No load-test UART snapshots found\n")


if __name__ == "__main__":
    main()
