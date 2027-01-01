#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the new service rule and recheck the tracked route under late grants."""

import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = HERE.parent / "tx-admission-20261230"
arb = runpy.run_path(str(HERE.parent / "retry-20261231/arbiter.py"))
route = runpy.run_path(str(prior / "proof/run.py"))
credits = runpy.run_path(str(prior / "credits/run.py"))


def once(src, a, b):
    assert src.count(a) == 1, a
    return src.replace(a, b)


def check(z, f, root):
    text = z.read_text()
    debug = f.read_text()
    for rtl in (text, debug):
        credits["verify_wiring"](rtl)
    for unit in ("arb4", "arb6", "tx_arb", "uarb4", "uarb6"):
        name = "arty_top_core_" + unit
        block = credits["extract"](text, name)
        assert block == credits["extract"](debug, name)
        if unit.startswith("u"):
            credits["run"](root / unit, unit, block)
            continue
        tx = unit == "tx_arb"
        h = "h" if tx else "r"
        out = "hdr" if tx else "req"
        params = {
            "VALID": h + "0_valid",
            "READY": h + "0_ready",
            "ROOM": out + "_ready",
            "OUT": out + "_valid",
            "GRANT": "arp" if tx else "control",
            "OTHERS": "(h1_valid || h2_valid || h3_valid)" if tx else "r1_valid",
            "N": "4" if tx else "2",
            "LAST": "3" if tx else "1",
        }
        checks = (HERE / "turn.svh").read_text()
        for k, v in params.items():
            checks = checks.replace("@" + k, v)
        model = "`undef FORMAL\n" + block.removesuffix("endmodule\n") + checks
        for task in ("prove", "cover"):
            arb["run"](root / unit / task, name, model, task)
        for label, old, new in [
            ("forget", "(~reserve) | deferred", "(~reserve)"),
            ("reuse", "(q0 & (~t0))", "q0"),
            ("fresh", "(~reserve) | deferred", "1'b1"),
        ]:
            arb["run"](root / unit / label, name, once(model, old, new), "bmc", "FAIL")
    mod = route["extract"](z)
    assert mod == route["extract"](f)
    checks = once(
        (prior / "proof/route.svh").read_text(),
        "assume (!reserve || competing == 0);",
        "",
    )
    checks = once(
        checks,
        "!eligible || debt != 0 || accept",
        "!eligible || debt != 0 || competing || accept",
    )
    model = (
        mod.removesuffix("endmodule\n")
        + checks
        + (HERE / "round.svh").read_text()
        + "endmodule\n"
    )
    route["test"](model, root / "route", "prove")
    short = once(model, "cover (waiting && |(overtaken & controls));", "")
    route["test"](short, root / "route", "cover")
    # Keep stimulus out of induction. The default nine steps cannot
    # cover a 352-cycle preparation followed by the next drain.
    long = root / "late"
    long.mkdir()
    witness = re.sub(r"^.*\bcover \(.*?;", "", model, flags=re.MULTILINE)
    witness = (
        witness.removesuffix("endmodule\n")
        + (HERE / "late.svh").read_text()
        + "endmodule\n"
    )
    assert witness.count("cover (") == 1
    (long / "checked.sv").write_text(witness)
    sby = (
        (prior / "proof/check.sby")
        .read_text()
        .replace("cover: depth 9", "cover: depth 359\ncover: skip 357")
    )
    (long / "check.sby").write_text(sby)
    with (long / "run.log").open("w") as log:
        subprocess.run(
            ["sby", "check.sby", "cover"],
            cwd=long,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=120,
        )
    assert "Reached cover statement in step 358" in (long / "run.log").read_text()
    print("guided cover PASS cycle 357 (SBY step 358)")


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
