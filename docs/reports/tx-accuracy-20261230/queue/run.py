#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify T3 collection, queueing, SFD comparison and retirement on the generated v9 store."""
import argparse
import hashlib
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "tx-expiry-20261230" / "store"))
import proof

proof.HERE = HERE
CUTS = "ok_e bad_e sfd_e full cookie_data quarantine ntp ntp_request anchor late outside lower"


BENCHES = {
    "capture": ("full cookie_full", 4, "57:59"),
    "queue": (CUTS, 4, 10),
    "accuracy": ("target_head t3_hi t3_mid t3_lo lag lag_head reply launched sfd_e pending", 2, 2),
    "retirement": ("ok_e bad_e sfd_e cookie_head", 4, 6),
    "watchdog": ("tick", 10, 12),
}


def summary(work):
    for name, assertions, witnesses in (("capture", 19, 7), ("queue", 27, 17), ("wrap", 0, 3),
                                        ("accuracy", 14, 11), ("retirement", 8, 5),
                                        ("watchdog", 5, 3), ("recovery", 0, 2)):
        folder = work / name
        design = (folder / "design.smt2").read_text()
        assert design.count("; yosys-smt2-assert ") == assertions
        assert design.count("; yosys-smt2-cover ") == witnesses
        if assertions:
            assert "Status: PASSED" in (folder / "base.log").read_text()
            assert "Temporal induction successful." in (folder / "induction.log").read_text()
        log = (folder / "cover.log").read_text()
        assert "Status: PASSED" in log
        hits = re.findall(r"Reached cover statement in step (\d+) at .*?: stage.sv:(\d+)\.", log)
        assert len({line for _, line in hits}) == witnesses
        print(f"{name} PASS assert={assertions} cover={witnesses}")
        source = (folder / "stage.sv").read_text().splitlines()
        for step, line in sorted(hits, key=lambda x: int(x[1])):
            print(f"  {step} {source[int(line)-1].strip()}")


def controls(work):
    cases = (
        ("queue", "target_order", "targets[cookie_wr[5:0]] <=", "targets[cookie_wr[5:0] ^ 6'd1] <=",
         "targets[slot] =="),
        ("queue", "target_read", "target_head <= targets[cookie_rd[5:0]];",
         "target_head <= targets[cookie_rd[5:0] ^ 6'd1];", "== sample_ref"),
        ("queue", "target_bit", "{classic, lower};", "{~classic, lower};", "targets[slot] =="),
        ("queue", "marker", "& lo[0]);", "& lo[1]);", "classic == mark"),
        ("accuracy", "limit", "(elapsed > 64'h35a)", "(elapsed >= 64'h35a)", "outside =="),
        ("accuracy", "drop_bias", "assign now = (time_rw[95:32] - bias);",
         "assign now = time_rw[95:32];", "now == captured"),
        ("accuracy", "lower", "assign lower = (timestamp -", "assign lower = (timestamp +",
         "lower + 64"),
        ("accuracy", "fallback", "? outside : late", "? outside : outside", "missed =="),
        ("accuracy", "t3_halves", "{{t3_hi, t3_mid}, t3_lo}", "{{t3_lo, t3_mid}, t3_hi}",
         "timestamp =="),
        ("retirement", "bad_receipt", "if (ok_e) begin", "if ((ok_e | bad_e)) begin", "pend =="),
        ("retirement", "wrong_stamp", "stamp <= capv;", "stamp <= now;", "stamps_data =="),
        ("watchdog", "threshold", "(quiet == 3'h7)", "(quiet == 3'h6)", "gap == due"),
        ("watchdog", "shorten", "recovery <= 400;", "recovery <= 399;", "elapsed_misses <= 400"),
        ("watchdog", "window", "quarantine = (gap | recovering);", "quarantine = gap;",
         "quarantine =="),
        ("queue", "stale_push", "{{6{1'b0}}, commit}", "7'b0", "stale =="),
        ("queue", "stale_pop", "{{6{1'b0}}, retire}", "7'b0", "stale =="),
        ("queue", "wrong_tag", "replies[cookie_wr[5:0]] <=", "replies[cookie_wr[5:0] ^ 6'd1] <=",
         "reply_ref =="),
        ("queue", "wrong_write", "baseline[cookie_wr[5:0]] <=", "baseline[cookie_wr[5:0] ^ 6'd1] <=",
         "baseline[slot] =="),
        ("queue", "wrong_read", "lag_head <= baseline[cookie_rd[5:0]];",
         "lag_head <= baseline[cookie_rd[5:0] ^ 6'd1];", "== sample_ref"),
        ("queue", "no_capture", "start_lag <= anchor;", "start_lag <= 0;", "start_lag =="),
        ("queue", "one_word", "((word_pos == 5'h0) ? anchor : start_lag);", "start_lag;",
         "baseline[slot] =="),
        ("queue", "no_deadline", "(sfd_e & missed)", "1'b0", "reject_w =="),
        ("queue", "too_early", "(sfd_e & missed)", "missed", "reject_w =="),
        ("queue", "after_sfd", "& (~launched));", "& 1'b1);", "reject_w =="),
    )
    for name, label, old, new, marker in cases:
        clean = work / name
        text = (clean / "stage.sv").read_text()
        assert text.count(old) == 1, (name, label)
        mutant = text.replace(old, new)
        dest = work / "mutants" / label
        dest.mkdir(exist_ok=True, parents=True)
        (dest / "stage.sv").write_text(mutant)
        (dest / "design.ys").write_bytes((clean / "design.ys").read_bytes())
        proof.run(dest, "design", ["yosys", "-Q", "design.ys"])
        log = proof.run(dest, "counterexample", ["yosys-smtbmc", "-s", "z3", "--presat",
                        "--noprogress", "-t", "12", "--dump-vcd", "trace.vcd", "design.smt2"],
                        expected=1)
        assert "Status: FAILED" in log and (dest / "trace.vcd").stat().st_size
        failures = re.findall(r"Assert failed in .*?: stage.sv:(\d+)\.", log)
        assert any(marker in mutant.splitlines()[int(n)-1] for n in failures), (label, failures)
        yield f"{label} rejected"


def main():
    import contextlib
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--same", type=Path, action="append", default=[])
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    top = args.top.resolve()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    stage = proof.extract(top)
    for path in [top, *args.same]:
        assert proof.extract(path) == stage, path
        print("top", hashlib.sha256(path.read_bytes()).hexdigest())
    with contextlib.redirect_stdout(sys.stderr):
        for name, (cuts, depth, horizon) in BENCHES.items():
            proof.single(top, work, name, cuts, depth, horizon)
        proof.single(top, work, "queue", CUTS, horizon="64:131", wrap=True)
        proof.single(top, work, "watchdog", "tick", horizon="407:410", wrap=True)
        proof.run(work, "compile", ["iverilog", "-g2012", "-s", "rotate", "-o", "rotate",
                                    str(top), str(HERE / "rotate.sv")])
        result = proof.run(work, "rotate", ["vvp", "rotate"])
        rejected = list(controls(work)) if args.mutations else []
    summary(work)
    assert "rotate PASS commits=192 reads=192 confirmed=96 rejected=96 aborts=9 blocked_full=1" in result
    print(result.splitlines()[0])
    for line in rejected:
        print(line)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions required")
    main()
