#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Apply independent monitors to the generated candidate units."""

import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
base = runpy.run_path(str(here.parents[2] / "s01-calendar-20270101/prove.py"))
work = Path(sys.argv[1])
top = (work / "units.v").read_text()
if not __debug__:
    raise RuntimeError("Enable assertions")
for key in sys.argv[2:] or ("quorum", "command"):
    name = (
        "arty_top_core_sync_engine_" + {"quorum": "selection", "command": "servo"}[key]
    )
    unit = base["unit"](top, name).removesuffix("endmodule")
    model = "`undef FORMAL\n" + unit + (here / (key + ".svh")).read_text()
    base["check"](work, key, model, name, 4, None, None)
    if key == "command":
        guided = model.removesuffix("endmodule\n") + (here / "guide.svh").read_text()
        base["run"](work / "command_cover", guided, "cover", 74, covers=3, unit=name)
        old = "elapsed >= 32'h42"
        assert guided.count(old) == 1
        base["run"](
            work / "command_bad",
            guided.replace(old, "elapsed >= 32'h51"),
            "bmc",
            62,
            True,
            unit=name,
        )
