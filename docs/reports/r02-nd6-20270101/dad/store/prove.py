#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Follow 24/32-byte NS descriptors up to the synchronized SFD in SYS."""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "confirmed/formal"))
from store import (
    STORE,
    cut,
    digest,
    monitor,
    original,
    remove_observer,
    replace_once,
    run,
)


def marker(raw):
    # Reuse the arbitrary-slot proof. Observe the actual IPv6 length and
    # compare the Ethernet byte offset independently of the RTL word selector.
    old = monitor("store")
    new = old
    for before, after in [
        ("f_len = 0, ", ""),
        (
            "reg [6:0] f_depth",
            """reg [15:0] f_size = 0;
wire f_len = f_size == 24 || f_size == 32;
reg [6:0] f_depth""",
        ),
        ("f_len <= 0;", "f_size <= 0;"),
        ("f_len <= f_second == 32;", "f_size <= f_second;"),
        ("f_off == 88", "f_off == 56 + f_size"),
        (
            "assert (ip6 == f_ipv6);",
            """assert (ip6 == f_ipv6);
    assert (nd_short == (f_size == 24));
    assert (nd_last == (f_size == 24 ? 20 : 22));""",
        ),
        ("if (f_off <= 16) assert (!f_len);", "if (f_off <= 16) assert (f_size == 0);"),
    ]:
        new = replace_once(new, before, after)
    return replace_once(cut(raw), old, new), new.count("assert (")


def guide(size, last):
    return (
        (HERE / "mark.svh")
        .read_text()
        .replace("@LENGTH@", str(size))
        .replace("@LAST@", str(last))
    )


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    raw = original(compact.read_text())
    if raw != remove_observer(original(sfd.read_text())):
        raise ValueError("store mismatch")
    print("store", digest(raw), flush=True)
    base, count = marker(raw)
    job = (
        base
        + """module f_trial(
  input clk, input rst, input blocked, input ok, input bad, input level,
  input [37:0] frame, input valid
);
"""
        + STORE
        + """ dut(
  .clk(clk), .rst(rst), .f_blocked(blocked), .f_ok(ok), .f_bad(bad), .f_src(level),
  .frames_data(frame), .frames_valid(valid)
);
endmodule
"""
    )
    print("marker", digest(job), flush=True)
    run(work / "marker", job, "f_trial", depth=3, count=count)
    for size, last in ((24, 20), (32, 22), (24, 22), (32, 20)):
        name = f"ns{size}_last{last}"
        hit = int((size, last) in ((24, 20), (32, 22)))
        cases = [
            f"f_commit && f_depth == 1 && f_class == {hit} && $past(f_blocked,2) && $past(f_blocked)",
            "f_sound && f_depth == 2 && f_edge && !nd_start && !nd_sfd",
            f"f_sound && f_depth == 1 && f_edge && nd_start == {hit} && !nd_sfd",
            f"f_sound && f_pop == 2 && f_depth == 0 && nd_sfd == {hit}",
        ]
        checks = "\n  ".join(f"cover ({c});" for c in cases)
        trial = replace_once(base, "// @COVERS@", checks) + guide(size, last)
        print(name, digest(trial), flush=True)
        run(work / name, trial, "f_trial", depth=65, task="cover", count=len(cases))

    for name, old, new, marker_line, size in [
        (
            "short",
            "nd_short <= (lo == 16'h18);",
            "nd_short <= 1'b0;",
            "assert (nd_short == (f_size == 24));",
            24,
        ),
        (
            "last20",
            "word_pos == nd_last",
            "word_pos == 5'd22",
            "if (f_commit) assert (nd_frame == f_class);",
            24,
        ),
        (
            "last22",
            "word_pos == nd_last",
            "word_pos == 5'd20",
            "if (f_commit) assert (nd_frame == f_class);",
            32,
        ),
        (
            "type",
            "lo == 16'h8700",
            "lo == 16'h8800",
            "assert (nd_type == (f_header && f_type));",
            24,
        ),
        (
            "slot",
            "solicitations[cookie_wr[5:0]] <=",
            "solicitations[cookie_wr[5:0] ^ 6'd1] <=",
            "assert (solicitations[f_slot] == f_tag);",
            24,
        ),
        (
            "all",
            "sfd_e) & nd_head",
            "sfd_e) & 1'b1",
            "assert (nd_start == (f_edge && f_tag));",
            32,
        ),
        (
            "late",
            "sfd_e) & nd_head",
            "ok_e) & nd_head",
            "assert (nd_start == (f_edge && f_tag));",
            24,
        ),
    ]:
        mutant = replace_once(base, old, new) + guide(size, 20 if size == 24 else 22)
        run(work / name, mutant, "f_trial", depth=65, task="bmc", failure=marker_line)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
