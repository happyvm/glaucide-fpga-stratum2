#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all four IPv6 neighbor cache slots on generated split-clock RTL."""

import hashlib
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[2] / "p02-top-20261231/check.py"))
UNIT = "arty_top_core_nbr"


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def cache(path):
    top = path.read_text()
    core = BASE["extract"](top, "arty_top_core")
    block = BASE["instance"](core, "nbr")
    for port, net, bits in [
        ("learn", "ndl_rx", 182),
        ("lookup", "ndlk_rx", 128),
        ("rsp", "ndr_tx", 50),
    ]:
        for field in ("data", "valid", "ready"):
            assert f".{port}_{field}({net}_{field})" in block
        assert f"wire [{bits - 1}:0] {net}_data;" in core
    for name in ("clk_net", "rst_net"):
        assert f".{name}({name})" in block
    tie = BASE["only"](r"\.flush\((\w+)\)", block)
    assert f"assign {tie} = 1'b0;" in core
    return BASE["extract"](top, UNIT)


def read(name):
    return (HERE / (name + ".svh")).read_text()


def model(raw, witness=None):
    banks = "".join(read("bank").replace("INDEX", str(i)) for i in range(4))
    monitor = once(read("cache"), "// @BANKS@", banks)
    monitor = once(monitor, "// @COVER@", read(witness) if witness else "")
    if witness == "expiry":
        # Separate bounded witnesses. Keep the real divider for induction.
        raw = once(raw, "age_div == 27'h2faf07f", "age_div == 27'd0")
        monitor = once(monitor, "age_div == 27'd49999999", "age_div == 27'd0")
    return raw.removesuffix("endmodule\n") + monitor, monitor


def main(compact, sfd, plain, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    raw = cache(compact)
    assert cache(sfd) == cache(plain) == raw, "different cache modules"
    print("cache RTL", hashlib.sha256(raw.encode()).hexdigest(), flush=True)
    for task, witness, depth in [
        ("prove", None, 3),
        ("cover", "cover", 7),
        ("cover", "expiry", 12),
    ]:
        text, monitor = model(raw, witness)
        print(witness or task, hashlib.sha256(text.encode()).hexdigest(), flush=True)
        BASE["run"](
            work / ("direct" if witness == "cover" else witness or "cache"),
            text,
            UNIT,
            depth=depth,
            task=task,
            count=monitor.count("assert (" if not witness else "cover ("),
        )
    for name, old, new, marker in [
        (
            "allocate",
            "assign insert = (((learn_valid & (~learn_data[3])) & (~learn_data[2])) & learn_data[0]);",
            "assign insert = ((learn_valid & (~learn_data[2])) & learn_data[0]);",
            "assert (v0 == $past(v0 || f_install0));",
        ),
        (
            "first_use",
            "age0 <= 8'b01111010;",
            "age0 <= 8'b01111001;",
            "assert (age0 == $past(f_age0));",
        ),
        (
            "stale",
            "if (action0[2])",
            "if (1'b0)",
            "assert (stale0 == $past(f_stale0));",
        ),
        (
            "router",
            "if ((new0 | action0[1]))",
            "if (new0)",
            "assert (router0 == $past(f_router0));",
        ),
        (
            "replace",
            "assign w0 = (new0 | action0[0]);",
            "assign w0 = new0;",
            "assert (mac0 == $past(f_mac0));",
        ),
    ]:
        mutant = once(raw, old, new)
        BASE["run"](
            work / name,
            model(mutant)[0],
            UNIT,
            depth=5,
            task="bmc",
            failure=marker,
        )

    # The same accelerated divider as in the expiry witnesses. Ignoring
    # age in the update path must now fail on an expired mapping.
    expired = once(raw, "((valid & lh0) & fresh0)", "(valid & lh0)")
    BASE["run"](
        work / "revive",
        model(expired, "expiry")[0],
        UNIT,
        depth=12,
        task="bmc",
        failure="assert ({age0,router0,mac0,stale0} == $past({age0,router0,mac0,stale0}));",
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
