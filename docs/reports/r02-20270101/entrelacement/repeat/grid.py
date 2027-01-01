#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the SFD offsets and the discretization gap on the two private tops."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CALENDAR = HERE.parents[2] / "s01-calendar-20270101"
h = runpy.run_path(str(CALENDAR / "prove.py"))
unit = h["unit"]


def wiring(path):
    src = path.read_text()
    core = "arty_top_core"
    for parent, child, pins in (
        (core, "clock", [".time_rw(fast_time)"]),
        (core, "epoch_time", [".time_rw(fast_time)", ".snapshot(epoch_snapshot)"]),
        (core, "rx_path", [".time_rw(epoch_snapshot)"]),
        (core, "tx_path", [".time_rw(fast_time)"]),
        (core + "_rx_path", "egress", [".time_rw(time_rw)"]),
        (core + "_tx_path", "store", [".time_rw(time_rw)"]),
    ):
        instance = unit(src, parent).split(f"  {parent}_{child} {child}(")
        assert len(instance) == 2
        body = instance[1].split("  );", 1)[0]
        assert all(body.count(pin) == 1 for pin in pins)

    epoch = unit(src, core + "_epoch_time")
    assert "assign snapshot = {time_rw[95:16], epoch_w};" in epoch
    rx = unit(src, core + "_rx_path_egress")
    assert "assign raw = time_rw[95:32];" in rx
    assert "assign stamp = {time_rw[15:0], (raw - 64'h1ee)};" in rx
    assert "latest <= stamp;" in rx
    tx = unit(src, core + "_tx_path_store")
    (fixed,) = re.findall(r"assign bias = \(1 \? 64'b([01]{64}) :", tx)
    assert int(fixed, 2) == 86
    assert "assign now = (time_rw[95:32] - bias);" in tx
    assert "assign capv = (sfd_e ? now : cap);" in tx
    assert "cap <= now;" in tx and "stamp <= capv;" in tx
    server = unit(src, core + "_server")
    (zero,) = re.findall(
        r"m_rxts <= \(\(n_rxts == 64'h0\) \? 64'b([01]{64}) : n_rxts\);", server
    )
    assert int(zero, 2) == 1
    return h["local"](src, core + "_clock", "clock")


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    clock = wiring(compact)
    assert clock == wiring(sfd)
    print("both profiles: RX -494, TX -86, RX 0 becomes 1")
    h["check"](work, "clock", clock, "arty_top_core_clock", 3, (2, 8), None)
    low, high = 0x2AED9E6469, 0x2AF89D2459
    assert f"inc>=96'h{low:x} && inc<=96'h{high:x}" in clock
    max9 = (9 * high + (1 << 32) - 1) >> 32
    min10 = (10 * low) >> 32
    assert (max9, min10) == (387, 429)
    print("up to 9 SYS edges <=", max9, "from 10 SYS edges >=", min10)
    rtl = (HERE / "grid.sv").read_text()
    assert "distance <= 387 || distance >= 429" in rtl
    assert "rx_raw - 64'd494" in rtl and "tx_raw - 64'd86" in rtl
    h["check"](work, "grid", rtl, "grid", 2, (4, 3), ("64'd86", "64'd107", 3))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
