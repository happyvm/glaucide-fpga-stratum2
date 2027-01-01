#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the SFD eligibility cut at the actual transfer of word 40."""

import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
cache = runpy.run_path(str(HERE.parents[2] / "p02-cache-20261231/prove.py"))


def sensitivity(cover, model):
    # Reuse only the external stimuli. Do not prescribe internal state.
    altered = cache["once"](
        model, "(o_last & (abort_reply | tx_guard))", "(o_last & tx_guard)"
    )
    line = next(
        i
        for i, row in enumerate(altered.splitlines(), 1)
        if "assert(accepted40 && valid40)" in row
    )
    cfg = cache["once"](
        (cover / "test.sby").read_text(), "mode cover", "mode bmc\nsmtc inputs.smtc"
    )
    for trace in sorted((cover / "test/engine_0").glob("trace*.smtc")):
        dest = cover.parent / ("ignore_abort_" + trace.stem)
        dest.mkdir()
        (dest / "store.sv").write_text(altered)
        (dest / "test.sby").write_text(cfg + "inputs.smtc\n")
        stimuli = trace.read_text()
        (dest / "inputs.smtc").write_text(stimuli[stimuli.index("state 0\n") :])
        with (dest / "log").open("w") as log:
            result = subprocess.run(
                ["sby", "test.sby"],
                check=False,
                cwd=dest,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode == 0 and (dest / "test/PASS").exists():
            continue
        if result.returncode == 2 and any(
            "failed assertion" in row and f"store.sv:{line}." in row
            for row in (dest / "test/FAIL").read_text().splitlines()
        ):
            print("ignore_abort rejected")
            return
        raise RuntimeError(f"Unexpected result in {dest}")
    raise RuntimeError("No abort witness detected the mutation")


def main(compact, sfd, work):
    for name, src in (("compact", compact), ("sfd", sfd)):
        unit, rtl = cache["server"](src.read_text(), set())
        spec = (HERE / "freeze.svh").read_text()
        model = cache["once"](rtl, "endmodule", spec + "\nendmodule")
        cache["run"](work / name, model, depth=3, unit=unit)
        smt = (work / name / "test/model/design_smt2.smt2").read_text()
        print("assertions", smt.count("; yosys-smt2-assert "))
        cache["run"](work / (name + "_cover"), model, "cover", 40, covers=3, unit=unit)
        if name == "compact":
            sensitivity(work / "compact_cover", model)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
