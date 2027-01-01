#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local assertions on the split clock NTP client, filter, selection and server."""

import hashlib
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "s01-calendar-20270101"
base = runpy.run_path(str(OLD / "prove.py"))
check = base["check"]

SPECS = {
    "admin": ("client", 3, None, None),
    "client": (
        "client",
        3,
        (1, 42),
        ("changed ? 4'b1111 : rebase_pending", "changed ? 4'b0111 : rebase_pending"),
    ),
    "filter": (
        "sync_engine_filter",
        3,
        (3, 4),
        ("advance ? 4'b0000 : initialized", "advance ? 4'b1111 : initialized"),
    ),
    "selection": (
        "sync_engine_selection",
        3,
        (3, 4),
        ("ever <= 1'b0;", "ever <= 1'b1;"),
    ),
    "state": ("sync_engine_state", 3, (1, 5), ("servo_synced & fresh", "1'b1 & fresh")),
    "server": (
        "server",
        3,
        None,
        ("sync ? s_in : 8'b00010000", "sync ? s_in : 8'b00000010"),
    ),
    "recovery": (
        "sync_engine_servo",
        3,
        (3, 72),
        ("~(panic_first & clean)", "~(clean)"),
    ),
    "transport": (
        "drain",
        55,
        (2, 54),
        ("assign out_sy = (current & sy);", "assign out_sy = current;"),
    ),
}


def model(top, key, name):
    extra = (HERE / (key + ".svh")).read_text()
    if name == "drain":
        return (
            base["status"](top).removesuffix((OLD / "status.svh").read_text()) + extra
        )
    rtl = base["unit"](top, name)
    if key == "server":
        # No constraint on admission, match, freshness or the result of signing.
        # The assertion only concerns the header latched before any output word.
        for term in (
            "allowed",
            "leaked",
            "valid_w",
            "matching",
            "fresh",
            "monotonic",
            "distinct_tx",
            "stamp_alias",
            "ra_n",
        ):
            width = "[127:0]" if term == "ra_n" else ""
            rtl, n = re.subn(
                rf"^  assign {term} = .*;$",
                f"  (* anyseq *) wire {width} f_{term}; assign {term} = f_{term};",
                rtl,
                flags=re.MULTILINE,
            )
            assert n == 1, term
        if "aes_state == wire_tag" in rtl:
            rtl = rtl.replace("(aes_state == wire_tag)", "f_match")
            rtl = rtl.replace("endmodule", "(* anyseq *) wire f_match;\nendmodule")
    return "`undef FORMAL\n" + rtl.removesuffix("endmodule") + extra


def main(compact, work, *keys):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    top = compact.read_text()
    for key in keys or SPECS:
        suffix, depth, covers, mutation = SPECS[key]
        name = "drain" if suffix == "drain" else "arty_top_core_" + suffix
        rtl = model(top, key, name)
        print(key, hashlib.sha256(rtl.encode()).hexdigest(), flush=True)
        if mutation:
            mutation = (*mutation, 54 if key == "transport" else 12)
        guide = HERE / (key + "_guide.svh")
        check(work, key, rtl, name, depth, None if guide.exists() else covers, mutation)
        if guide.exists():
            guided = rtl.removesuffix("endmodule\n") + guide.read_text()
            base["run"](
                work / (key + "_cover"),
                guided,
                "cover",
                covers[1],
                covers=covers[0],
                unit=name,
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
