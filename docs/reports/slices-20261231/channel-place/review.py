#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare routed utilization while explicitly retaining the failed timing result."""
import csv
from decimal import Decimal
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "density"))
from measure_density import number


def row(run):
    reports = run / "route/reports"
    timing = (reports / "timing_hold50.rpt").read_text()
    fields = timing.split("WNS(ns)", 1)[1].splitlines()[2].split()
    setup, hold, tns = (Decimal(fields[i]) for i in (0, 4, 1))
    failed = int(fields[2])
    if len(fields) != 12 or min(hold, Decimal(fields[8])) < 0:
        raise ValueError(f"{run}: hold or pulse width")
    routes = (reports / "route_status.rpt").read_text()
    def net_count(label):
        value, = re.findall(r"# of " + label + r"\.+\s*:\s*(\d+) :", routes)
        return int(value)

    errors = net_count("nets with routing errors")
    if net_count("routable nets") - net_count("fully routed nets") != errors:
        raise ValueError(f"{run}: inconsistent net inventory")
    if errors != int(run.name == "chan8"):
        raise ValueError(f"{run}: unexpected route status")
    log = (run / "route.log").read_text().splitlines()
    if f"max slack {setup} ns" not in log:
        raise ValueError("setup summary")
    if run.name == "chan4":
        with (run / "failure.tsv").open() as stream:
            paths = list(csv.DictReader(stream, delimiter="\t"))
        if not (failed == len(paths) == 8
                and {p["source"] for p in paths} == {"u_top/core/client/plo_reg[2]/C"}
                and {p["target"] for p in paths} == {f"u_top/core/smp_chan/head_reg[{i}]/D"
                                                      for i in range(210, 218)}
                and min(Decimal(p["slack_ns"]) for p in paths) == setup < 0
                and all(Decimal(p["slack_ns"]) < 0 for p in paths) and tns < 0):
            raise ValueError("unexpected setup failure inventory")
        status = "REJECTED_SETUP"
    else:
        if failed or tns or setup < 0 or f"min slack {hold} ns" not in log:
            raise ValueError(f"{run}: unexpected timing")
        status = "PASS"
        if errors:
            drc = (reports / "bitstream_checks.rpt").read_text()
            net = "u_top/core/client/u_net_bufg[213]"
            if (net not in routes or drc.count(net) < 2 or
                    set(re.findall(r"^(\S+)#\d+ Error$", drc, re.M)) != {"RTSTAT-2", "RTSTAT-5"}):
                raise ValueError("unexpected routing failure")
            status = "REJECTED_ROUTE"
    util = (reports / "utilization.rpt").read_text()
    counts = [number(util, field) for field in ("Slice", "Slice LUTs", "Slice Registers",
                                               "Unique Control Sets", "Block RAM Tile", "DSPs")]
    return [run.name, status, *counts, errors, setup, hold, tns, failed]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["profile", "status", "slices", "lut", "ff", "control_sets", "bram36", "dsp",
                     "routing_errors", "reported_setup_ns", "reported_hold_ns", "tns_ns",
                     "setup_failing_endpoints"])
    for run in map(Path, sys.argv[1:]):
        writer.writerow(row(run))
