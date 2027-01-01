#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the NS classifier, descriptor alignment and SFD marker in SYS."""

import os
import sys
from pathlib import Path

from prove import HERE, digest, extract, monitor, only, prior, replace_once, run

STORE = "arty_top_core_tx_path_store"


def original(text):
    wrapper = extract(text, "arty_top")
    mac = extract(text, "arty_top_mii_tx")
    core = extract(text, "arty_top_core")
    path = extract(text, "arty_top_core_tx_path")
    store = extract(text, STORE)
    net = extract(text, "arty_top_core_icmp6")
    # Structural checks only. The SYS proof begins at the sampled TX level.
    assert ".sfd(tsfd)" in only(r"^  arty_top_mii_tx mii_tx\(\n.*?^  \);", wrapper)
    assert ".tx_sfd(tsfd)" in only(r"^  arty_top_core core\(\n.*?^  \);", wrapper)
    assert "assign sfd = (1 ? pre_sfd : o_sfd);" in mac
    assert "if (pre_sfd) begin\n        o_txd <= 13;" in mac
    assert ".sfd(tx_sfd)" in prior["instance"](core, "tx_path")
    assert "assign take_sfd = ((sfd & unres) & (~sfd_seen));" in store
    assert "if (take_sfd) begin\n        sfd_seen <= 1'b1;\n        t_sfd <= (~t_sfd);" in store
    for model, names in [(store, ("sf1", "sf2")), (net, ("sfd1", "sfd2"))]:
        for name in names:
            assert f'(* ASYNC_REG = "TRUE" *) reg {name} ' in model
    # The SYS output is directly wired to the resolver in the split top.
    for block in ("icmp6", "tx_path"):
        assert ".nd_sfd(nd_sfd)" in prior["instance"](core, block)
    inst = only(r"^  arty_top_core_tx_path_store store\(\n.*?^  \);", path)
    assert ".sfd(sfd)" in inst
    assert ".nd_sfd(nd_sfd)" in inst
    assert "output nd_sfd" in path
    assert "input nd_sfd" in net
    return store


def remove_observer(text):
    text = replace_once(text, "  output debug_sfd_toggle,\n  output [32:0] debug_sfd_sample,\n", "")
    return replace_once(text, """  arty_debug_sfd_source debug_sfd_source (
    .clk(clk), .rst(rst), .commit(commit),
    .write_slot(cookie_wr[5:0]), .read_slot(cookie_rd[5:0]),
    .header_port(wr & length_word), .destination_port(frames_data[37:22]),
    .reply(ntp & ~ntp_request), .ipv6(ip6), .signed_reply(signed_reply),
    .tx_done(ok_e), .rx_stamp(cookie_head[63:0]), .tx_stamp(capv),
    .toggle(debug_sfd_toggle), .sample(debug_sfd_sample)
  );
""", "")


def cut(raw):
    # Allow all SYS data backpressure sequences, synchronized retirement
    # events and sampled departure levels. Keep the 64 real descriptor slots.
    for old, new in [
        ("input clk,", "input clk, input f_blocked, input f_ok, input f_bad, input f_src,"),
        ("assign full = ((wptr ^ rb) == 11'h400);", "assign full = f_blocked;"),
        ("assign ok_e = (ok2 ^ ok3);", "assign ok_e = f_ok;"),
        ("assign bad_e = (bd2 ^ bd3);", "assign bad_e = f_bad;"),
        ("sf1 <= t_sfd;", "sf1 <= f_src;"),
        ("initial for (solicitations_i = 0; solicitations_i < 64; solicitations_i = solicitations_i + 1) solicitations[solicitations_i] = 0;", ""),
    ]:
        raw = replace_once(raw, old, new)
    return raw.removesuffix("endmodule\n") + monitor("store")


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    raw = original(compact.read_text())
    if raw != remove_observer(original(sfd.read_text())):
        raise ValueError("store mismatch")
    print("store", digest(raw), flush=True)
    base = cut(raw)
    job = base + """module f_trial(
  input clk, input rst, input blocked, input ok, input bad, input level,
  input [37:0] frame, input valid
);
arty_top_core_tx_path_store dut(
  .clk(clk), .rst(rst), .f_blocked(blocked), .f_ok(ok), .f_bad(bad), .f_src(level),
  .frames_data(frame), .frames_valid(valid)
);
endmodule
"""
    print("marker", digest(job), flush=True)
    run(work / "marker", job, "f_trial", depth=3, count=monitor("store").count("assert ("))
    cases = [
        "f_commit && f_depth == 1 && f_class && $past(f_blocked,2)",
        "f_sound && f_depth == 2 && f_edge && !nd_start && !nd_sfd",
        "f_sound && f_depth == 1 && f_edge && nd_start && !nd_sfd",
        "f_sound && f_depth == 0 && nd_sfd",
    ]
    checks = "\n  ".join(f"cover ({c});" for c in cases)
    trial = replace_once(base, "// @COVERS@", checks) + monitor("mark")
    print("mixed", digest(trial), flush=True)
    run(work / "mixed", trial, "f_trial", depth=65, task="cover", count=len(cases))
    for name, old, new, marker in [
        ("type", "lo == 16'h8700", "lo == 16'h8800", "assert (nd_type == (f_header && f_type));"),
        ("slot", "solicitations[cookie_wr[5:0]] <=", "solicitations[cookie_wr[5:0] ^ 6'd1] <=",
         "assert (solicitations[f_slot] == f_tag);"),
        ("all", "sfd_e) & nd_head", "sfd_e) & 1'b1", "assert (nd_start == (f_edge && f_tag));"),
        ("late", "sfd_e) & nd_head", "ok_e) & nd_head", "assert (nd_start == (f_edge && f_tag));"),
    ]:
        mutant = replace_once(base, old, new) + monitor("mark")
        run(work / name, mutant, "f_trial", depth=65, task="bmc", failure=marker)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
