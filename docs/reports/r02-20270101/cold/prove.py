#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the cold-start rule on the three generated France servo instances."""
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[1] / "s01-calendar-20270101/prove.py"))
NAME = "arty_top_core_sync_engine_servo"


def main(tops, work):
    models = []
    for path in ("rtl", "synth/rtl", "plain"):
        text = (tops / path / "arty_top.v").read_text()
        models.append(BASE["unit"](text, NAME))
    assert len(set(models)) == 1
    print("France mixed, SFD, clear servo match PASS")
    model = ("`undef FORMAL\n" + models[0].removesuffix("endmodule")
             + (HERE / "acquisition.svh").read_text())
    BASE["check"](work, "cold", model, NAME, 3, (7, 4), None)
    for label, old, new in [
        ("unguarded", " & (~too_early)", ""),
        ("target_only", " | ((~big) & live_age[31])", ""),
    ]:
        assert model.count(old) == 1
        BASE["run"](work / label, model.replace(old, new), task="bmc",
                    depth=3, fail=True, unit=NAME)
        failure = (work / label / "test" / "FAIL").read_text()
        assert "failed assertion" in failure and "store.sv:" in failure


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(*(Path(x).resolve() for x in sys.argv[1:]))
