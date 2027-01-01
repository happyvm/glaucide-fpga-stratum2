#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay N01 on the split France build. Test before and after assignment separately."""
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "network-20261230/ip"
sys.path.insert(0, str(BASE))
import check as ip


def events(work, batch):
    return ip.score._events((work / (batch + ".log")).read_text().splitlines())


def main(top, work):
    # Test the original early IPv6 batch on the real unmodified top.
    boot = work / "boot"
    ip.build(top, boot)
    batches = dict(ip.scenarios(icmp4_errors=True))
    ip.simulate(boot, "v6_parts", batches["v6_parts"])
    ev = events(boot, "v6_parts")
    assert len(ev["IP"]) == len(batches["v6_parts"]) == 11
    assert all(family == 6 and not flags for _, family, _, _, flags, _ in ev["IP"])
    assert not ev["DEC"] and len(ip.transport(ev)) == 1
    print("IPv6 before DAD: 11/11 silent, only startup ARP transmitted", file=sys.stderr)

    ready = work / "ready"
    ip.build(top, ready, ("-s", "assigned_fixture", HERE / "assigned.sv"))

    def replay(batch):
        folder = work / batch
        folder.mkdir()
        # Never change the DAD setting for the IPv4 regression.
        binary = boot if batch.startswith("v4_") else ready
        (folder / "sim").symlink_to(binary / "sim")
        ip.simulate(folder, batch, batches[batch])
        shutil.copyfile(folder / (batch + ".log"), work / (batch + ".log"))
        return list(ip.inspect(batch, batches[batch], events(work, batch)))

    with (BASE / "results.csv").open() as stream:
        header, *original = csv.reader(stream)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(header)
    with ThreadPoolExecutor(6) as pool:
        rows = [list(map(str, row)) for batch in pool.map(replay, batches) for row in batch]
    assert len(original) == len(rows) == 175
    changes = {a[3] for a, b in zip(original, rows, strict=True) if a != b}
    assert changes == {"closed_options", "length_zero"}, changes
    writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(*(Path(x).resolve() for x in sys.argv[1:]))
