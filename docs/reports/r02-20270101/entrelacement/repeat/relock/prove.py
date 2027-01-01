#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound reacquisition on the two four-peer France tops."""

import hashlib
import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E1 = HERE.parents[1]
epoch = runpy.run_path(str(E1 / "epochs/prove.py"))
pending = runpy.run_path(str(E1 / "pending/verify.py"))
unit = epoch["unit"]
check = epoch["check"]
once = epoch["once"]


def wiring(text):
    epoch["wiring"](text)
    for module, signals in (
        ("client", {"samples": "smp_tx"}),
        ("sync", {"samples": "smp_rx"}),
        ("sync_samples", {"inp": "samples", "out": "a_tx"}),
        ("sync_engine", {"samples": "a_rx"}),
        ("sync_engine_filter", {"samples": "samples", "stats": "st_tx"}),
        ("sync_engine_selection", {"stats": "st_rx", "selected": "sel_tx"}),
        ("sync_engine_fork", {"inp": "sel_rx", "a": "sv_tx"}),
        ("sync_engine_servo", {"sel": "sv_rx"}),
    ):
        (ports,) = re.findall(
            rf"^  arty_top_core_{module} \w+\((.*?)\n  \);",
            text,
            re.MULTILINE | re.DOTALL,
        )
        for pin, net in signals.items():
            for kind in ("data", "valid", "ready"):
                assert ports.count(f".{pin}_{kind}({net}_{kind})") == 1


def model(src, name, monitor):
    rtl = unit(src, name)
    assert "assign now_t = time_rw[89:58];" in rtl or monitor != "wait"
    return (
        "`undef FORMAL\n"
        + rtl.removesuffix("endmodule")
        + (HERE / f"{monitor}.svh").read_text()
    )


def witness(src):
    # Reuse the E1 client pin map and actual upstream settings only.
    old = pending["guided"](pending["model"](src))
    base, _ = old.split(
        (E1 / "pending/pending.svh").read_text().split("(* anyconst *)")[0]
    )
    target = once(
        (HERE / "wait.svh").read_text(),
        "(* anyconst *) reg [1:0] row;",
        "wire [1:0] row=0;",
    )
    return (
        base + target.removesuffix("endmodule\n") + (HERE / "witness.svh").read_text()
    )


def simulate(work, rtl, label, expected):
    dest = work / label
    dest.mkdir()
    (dest / "client.sv").write_text(rtl)
    with (dest / "compile.log").open("w") as log:
        subprocess.run(
            ["iverilog", "-g2012", "-s", "tb", "-o", "sim", "client.sv"],
            cwd=dest,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    trace = subprocess.run(
        ["vvp", "sim"],
        cwd=dest,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=True,
    ).stdout
    (dest / "witness.log").write_text(trace)
    if label == "guided":
        assert "ERROR" not in trace
        events = re.findall(
            r"^(rebase|wait|fire|resend) (\d+) (\d+)$", trace, re.MULTILINE
        )
        assert [(a, int(c)) for a, b, c in events] == [
            ("rebase", 1),
            ("wait", 127),
            ("fire", 128),
            ("resend", 128),
        ]
        for evt in events:
            print(*evt, flush=True)
    else:
        errors = re.findall(r"^ERROR: client.sv:(\d+):", trace, re.MULTILINE)
        assert errors and expected in rtl.splitlines()[int(errors[0]) - 1]
        print(label, "rejected", flush=True)


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    lo, hi = 0x2AED9E6469, 0x2AF89D2459
    earliest = ((127 << 58) // hi + 1) * 10 - 130
    latest = ((1 << 64) // lo + 1) * 10
    assert earliest == 1983383180 and latest == 1000500260
    print("earliest_ns", earliest, "second_ns", latest, flush=True)
    shared = min(
        (a & b).bit_count()
        for a in range(16)
        for b in range(16)
        if a.bit_count() >= 3 and b.bit_count() >= 3
    )
    assert shared == 2
    print("minimum common peers", shared, flush=True)
    a, b = compact.read_text(), sfd.read_text()
    for profile, text in (("compact", a), ("sfd", b)):
        print(profile, hashlib.sha256(text.encode()).hexdigest(), flush=True)
        wiring(text)
        name = "arty_top_core_client"
        check(work, profile, model(text, name, "wait"), name, 3, None, None)
        rtl = witness(text)
        simulate(work / profile, rtl, "guided", None)
        simulate(
            work / profile,
            once(rtl, "f_sent} << 11'h2", "1'b0} << 11'h2"),
            "forgot",
            "assert(!served || (m_fl[row][2] && active));",
        )
        simulate(
            work / profile,
            once(rtl, "f_sent} << 32'h7", "f_sent} << 32'h6"),
            "half",
            "assert(!scan_decide || !scan_action[4:3]);",
        )
    for suffix, key in (("filter", "source"), ("selection", "majority")):
        name = "arty_top_core_sync_engine_" + suffix
        rtl = model(a, name, key)
        assert rtl == model(b, name, key)
        check(work, key, rtl, name, 3, None, None)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
