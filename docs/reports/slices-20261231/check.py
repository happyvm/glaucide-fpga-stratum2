#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify a measured SFD candidate against its own reviewed post-route data."""
import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "qualification-20261231"))
sys.path.insert(0, str(HERE.parent / "local-20261231"))
import signoff
import timing
from measure import one, report, require
from occupancy import summarize


def main():
    expected_sets = {"high": 1263, "area": 1243, "seq": 1225, "compact": 1144,
                     "medium": 1144, "uart": 1299, "selection": 1229,
                     "selection/pair/rem": 1222, "selection/pair/square": 1196,
                     "server/writes": 1223, "server/shared": 1249,
                     "server/auto/writes": 807, "server/auto/shared": 876,
                     "density/net256": 1229, "density/net512": 1229,
                     "density/sys128": 1225, "density/merge": 1160,
                     "density/region": 1234, "density/force128": 1342,
                     "density/force512": 1104,
                     "packing/region_merge": 1158, "packing/region_nopsip": 756,
                     "packing/region_both": 702, "packing/net_auto": 808,
                     "auto/sys_auto": 756, "auto/root_auto": 808,
                     "auto/all_auto": 756, "auto/uart_auto": 829,
                     "memory/distributed": 1157, "memory/block": 1191,
                     "data-fifo/completion": 1206, "data-fifo/payload": 1238,
                     "filter": 1233, "jitter": 1188, "banks": 835, "tx-depth": 789,
                     "tx-depth/density/floor25/reference": 802, "tx-depth/density/floor25/reduced": 780,
                     "tx-depth/density/floor39/reference": 799, "tx-depth/density/floor39/reduced": 817,
                     "uart-crc-nd/uart": 1231, "uart-crc-nd/fcs": 1205, "uart-crc-nd/icmp6": 1190,
                     "uart-crc-nd/force128": 1383}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=expected_sets)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    base = args.folder.resolve()
    reviewed = HERE / args.variant
    route, paths = base / "route", base / "paths"
    images = ["route/post_route.dcp", "final/arty_sfd.bit"]
    manifest = [f"{hashlib.sha256((base / name).read_bytes()).hexdigest()}  {name}"
                for name in images]
    require(manifest == (reviewed / "images.sha256").read_text().splitlines(), "image identity")
    expected = expected_sets[args.variant]
    util = (route / "reports/utilization.rpt").read_text()
    require(int(one(r"^\| Unique Control Sets +\| +(\d+) +\|", util)) == expected, "control set count")
    with_warning = ("high", "area", "seq", "uart", "selection", "selection/pair/rem",
                    "server/writes", "server/shared", "density/net256", "density/net512",
                    "density/sys128", "density/region", "density/force128",
                    "data-fifo/completion", "data-fifo/payload", "filter",
                    "uart-crc-nd/uart", "uart-crc-nd/fcs", "uart-crc-nd/force128")
    controls = expected if args.variant in with_warning else None
    if controls is not None:
        print("Additional warning ULMTCS-1:", controls, "control sets")
    block_trial = args.variant == "memory/block"
    extra_ram = {
        "filter": [], "jitter": [], "banks": [], "uart-crc-nd/uart": [], "uart-crc-nd/fcs": [], "uart-crc-nd/icmp6": [],
        "uart-crc-nd/force128": [], "tx-depth": [],
        "data-fifo/completion": ["tx_path/store/" + name for name in
                                 ("baseline_reg", "cookies_reg_0", "targets_reg")],
        "data-fifo/payload": ["udp4_tx/mem_reg", "udp6_tx/mem_reg"],
    }
    inventory = None
    if args.variant in extra_ram or args.variant.startswith(("packing/", "auto/", "server/auto/", "tx-depth/density/")):
        inventory = (HERE / "data-fifo/base-ram.txt").read_text().splitlines()
        require(len(set(inventory)) == len(inventory) == 57, "reference RAM warnings")
        inventory.extend("u_top/core/" + name for name in extra_ram.get(args.variant, ()))
    has_sync = args.variant in ("filter", "jitter", "banks", "tx-depth") or args.variant.startswith(
        ("selection/pair/", "server/", "density/", "packing/", "auto/", "memory/", "data-fifo/", "uart-crc-nd/", "tx-depth/density/"))
    sync = reviewed / "sync.tsv" if has_sync else None
    timing.main(route, paths, base / "gray", reference=reviewed / "gray.tsv",
                control_sets=controls, sync_reference=sync, block_trial=block_trial,
                ram_inventory=inventory)
    signoff.main(base / "final")
    summarize(base / "sites.tsv", route / "reports/utilization.rpt", False)
    metrics = {row[0]: row[1] for row in report(route, paths)}
    # Synchronous crossings may change after physical replication or logic remapping.
    # Match the entire clock-pair inventory reviewed for this particular DCP.
    cdc = (route / "reports/cdc_summary.rpt").read_text()
    rows = [" ".join(line.split()) for line in cdc.splitlines()
            if line.startswith(("Info ", "Warning ", "Critical "))]
    require(rows == (reviewed / "cdc.txt").read_text().splitlines(), "CDC inventory")
    bram = {"memory/block": "88.5", "data-fifo/completion": "57", "data-fifo/payload": "55"}
    require(metrics["Block RAM Tile"] == bram.get(args.variant, "54") and
            metrics["DSPs"] == "5", "BRAM/DSP")
    print("Slice delta vs lot 26", int(metrics["Slice"]) - 13824)


if __name__ == "__main__":
    main()
