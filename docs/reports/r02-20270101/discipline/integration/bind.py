#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the elaborated selection path and bind D1 monitors to both top builds."""

import hashlib
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[2] / "s01-calendar-20270101/prove.py"))
unit = BASE["unit"]


def verify(text, debug):
    core = unit(text, "arty_top_core_sync_engine")
    assert "assign selection_tie6 = 3'b100;" in core
    assert ".n_en(selection_tie6)" in core
    for stage in ("sel", "sv", "ss"):
        for direction in ("tx", "rx"):
            assert f"wire [543:0] {stage}_{direction}_data;" in core
        marker = f"arty_top_txhdl_chan_selected #(.W(544)) {stage}_chan("
        assert core.count(marker) == 1
        block = core.split(marker)[1].split(");")[0]
        for direction in ("tx", "rx"):
            for field in ("data", "valid", "ready"):
                assert f".{direction}_{field}({stage}_{direction}_{field})" in block
    for instance, port, bus in (
        ("selection", "selected", "sel_tx"),
        ("fork_rw", "inp", "sel_rx"),
        ("fork_rw", "a", "sv_tx"),
        ("fork_rw", "b", "ss_tx"),
        ("servo", "sel", "sv_rx"),
        ("state", "sel", "ss_rx"),
    ):
        (block,) = re.findall(
            rf"^  arty_top_core_sync_engine_\w+ {instance}\(.*?^  \);",
            core,
            flags=re.MULTILINE | re.DOTALL,
        )
        for field in ("data", "valid", "ready"):
            assert f".{port}_{field}({bus}_{field})" in block
    assert "wire [485:0] st_rx_data;" in core
    if debug:
        assert core.count(".stat_data(st_rx_data[452:0])") == 2
        assert ".servo_data(sv_rx_data[508:0])" in core
        assert ".select_data(sel_rx_data[508:0])" in core
    return [
        unit(text, "arty_top_core_sync_engine_" + name)
        for name in ("selection", "servo", "fork", "state", "leap_apply")
    ]


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a, b = compact.read_bytes(), sfd.read_bytes()
    modules = verify(a.decode(), False)
    assert modules == verify(b.decode(), True)
    work.mkdir()
    (work / "units.v").write_text("\n".join(modules[:2]) + "\n")
    for name, rtl in [("compact", a), ("sfd", b)]:
        print(name, hashlib.sha256(rtl).hexdigest(), "wiring PASS")
    print("selection, servo, fork, state, leap_apply identical", flush=True)
    name = "arty_top_core_sync_engine_servo"
    servo = unit(a.decode(), name).removesuffix("endmodule")
    monitor = "`undef FORMAL\n" + servo + (HERE / "age.svh").read_text()
    BASE["check"](work, "age", monitor, name, 3, None, None)
    # Restore the previous comparison that truncated each date first.
    assert monitor.count("holdover_age >=") == 8
    BASE["run"](
        work / "age_bad",
        monitor.replace("holdover_age >=", "el >="),
        "bmc",
        5,
        True,
        unit=name,
    )

    guided = monitor.removesuffix("endmodule\n") + (HERE / "renew.svh").read_text()
    BASE["run"](work / "renewal_cover", guided, "cover", 67, covers=2, unit=name)
    old = "(~(proc & o_synced))"
    assert monitor.count(old) == 1
    BASE["run"](
        work / "renewal_bad",
        guided.replace(old, "1'b1"),
        "bmc",
        67,
        True,
        unit=name,
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
