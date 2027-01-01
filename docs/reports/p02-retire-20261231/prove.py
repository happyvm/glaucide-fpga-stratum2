#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Relate committed words, launches, SYS retirement and stamp delivery."""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
sys.path.insert(0, str(HERE.parent / "p02-mac-20261231"))
from store import build, once, run
from verify import compare


def design(top):
    # Reuse the two independently enabled clocks, arbitrary RAM collision
    # value and pointer checks. Undo both abstractions of the word proof.
    text, _ = build(top).split("`ifndef POINTERS")
    for old, new in [
        (
            "input allow, input cookies_full,",
            "input cancel, input [75:0] payload, input space_full, input word_ready, input terminal,",
        ),
        (
            "assign cookie_full = cookies_full;",
            "assign cookie_full = ((cookie_wr ^ cookie_rd) == 7'h40);",
        ),
        ("(have & read_valid) & allow", "(have & read_valid) & (busy | free)"),
        (
            "have && allow && tx_frames_ready",
            "have && (busy || free) && tx_frames_ready",
        ),
        ("assign invalid = (cancel2 & unres);", "assign invalid = (cancel & unres);"),
        (
            "initial for (cookies_i = 0; cookies_i < 64; cookies_i = cookies_i + 1) cookies[cookies_i] = 0;",
            "",
        ),
    ]:
        text = once(text, old, new)
    (line,) = re.findall(r"  assign cookie_data = .*?;", text)
    return once(text, line, "  assign cookie_data = payload;")


def stamps(text, abstract):
    text, _ = text.split("// Within an arc")
    if abstract:
        for old, new in [
            ("assign full = ((wptr ^ rb) == 11'h400);", "assign full = space_full;"),
            ("(have & read_valid) & (busy | free)", "word_ready & (busy | free)"),
            ("assign hlast = readq[0];", "assign hlast = terminal;"),
        ]:
            text = once(text, old, new)
    return text + (HERE / "stamp.svh").read_text()


def induction(work, text, expected, defines=""):
    run(work, text, depth=2, defines=defines)
    smt = (work / "test/model/design_smt2.smt2").read_text()
    n = len(re.findall(r"^; yosys-smt2-assert ", smt, re.MULTILINE))
    if (
        n != expected
        or "successful proof by k-induction" not in (work / "test/PASS").read_text()
    ):
        raise ValueError((work, n))
    print(n, "assertions", flush=True)


def simulate(work, text):
    work.mkdir(parents=True)
    source, _ = text.split("// Within an arc")
    (work / "store.sv").write_text(
        source + "endmodule\n" + (HERE / "recycle.sv").read_text()
    )
    subprocess.run(
        ["iverilog", "-g2012", "-s", "recycle", "-o", "run", "store.sv"],
        check=True,
        cwd=work,
    )
    subprocess.run(["vvp", "run"], check=True, cwd=work)


def controls(work, text, retire):
    # Keep actual RAM, publication and feedback for all reachable examples.
    stimulus = (HERE / "witness.svh").read_text()
    full = once(stamps(text, False), "endmodule", stimulus)
    run(work / "cover", full, "cover", 60, covers=6)
    for line in (work / "cover/test/PASS").read_text().splitlines():
        if "reached cover statement" in line:
            print("cover", line.split("step ")[-1])
    simulate(work / "recycle", text)
    prefix = stimulus.split("    if (rst) begin")[0] + "end\nendmodule\n"
    word = once(retire, "endmodule", prefix)
    for name, base, old, new in [
        (
            "unpublished",
            word,
            "assign have = (rptr != cpt);",
            "assign have = (rptr != wptr);",
        ),
        ("boundary", word, "assign hlast = readq[0];", "assign hlast = !readq[0];"),
        ("prefetch", full, "cookies[cookie_rd[5:0]]", "cookies[cookie_rd[5:0] ^ 6'd1]"),
        (
            "double",
            full,
            "cookie_rd <= (cookie_rd + 7'h1);",
            "cookie_rd <= (cookie_rd + 7'h2);",
        ),
        ("early", full, "ok2 <= ok1;", "ok2 <= t_ok;"),
        ("false_stamp", full, "if (ok_e) begin", "if (ok_e || bad_e) begin"),
        ("stale", full, "stamp <= capv;", "stamp <= cap;"),
        ("loss", full, "if (send) begin", "if (pend) begin"),
        ("reset", full, "pend <= 0;", "pend <= pend;"),
    ]:
        run(work / name, once(base, old, new), "bmc", 35, True)


def main(compact, sfd, work):
    compare(compact, sfd)
    text = design(compact)
    retire = text + (HERE / "retire.svh").read_text()
    induction(work / "retire", retire, 45)
    induction(work / "stamp", stamps(text, True), 36, "-DABSTRACT")
    controls(work, text, retire)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
