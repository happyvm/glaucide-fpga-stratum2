#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the evidence on the generated clock filter and selection inputs."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[3] / "s01-calendar-20270101/prove.py"))


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for label in ("filter", "selection"):
        name = "arty_top_core_sync_engine_" + label
        rtl = BASE["unit"](a, name)
        assert rtl == BASE["unit"](b, name)
        model = (
            "`undef FORMAL\n"
            + rtl.removesuffix("endmodule")
            + (HERE / (label + ".svh")).read_text()
        )
        BASE["check"](work, label, model, name, 3, None, None)

    # All ages in integer seconds modulo the era. Use arbitrary timestamps
    # rather than making any monotonicity assumption on the filter winners.
    BASE["check"](
        work, "windows", (HERE / "windows.sv").read_text(), "windows", 2, None, None
    )
    step = HERE.parents[1] / "step"
    name = "arty_top_core_sync_engine_servo"
    rtl = BASE["unit"](a, name)
    assert rtl == BASE["unit"](b, name)
    model = "`undef FORMAL\n" + rtl.removesuffix("endmodule")
    score = (step / "command.svh").read_text().removesuffix("endmodule\n")
    # Keep the first minimum's T4 through the second group.
    guide = (step / "guide.svh").read_text()
    assert guide.count("{2'b11, reading") == guide.count("362'b0, reading") == 1
    guide = guide.replace("{2'b11, reading", "{1'b1, 2'b11, reading")
    guide = guide.replace("362'b0, reading", "362'b0, (tick==59 ? 32'd100 : reading)")
    model += score + guide
    BASE["run"](work / "unchanged", model, "cover", 74, covers=3, unit=name)
    old = "(ev | evidence) & majority"
    assert model.count(old) == 1
    BASE["run"](
        work / "blocked",
        model.replace(old, "ev & majority"),
        "bmc",
        62,
        True,
        unit=name,
    )
    failure = (work / "blocked/test/FAIL").read_text()
    line = model[: model.index("assert(confirmed==service)")].count("\n") + 1
    assert f"store.sv:{line}." in failure


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
