#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the SYS queue and the eight-miss watchdog on the generated v8 store."""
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
CUTS = "ok_e bad_e sfd_e full cookie_data quarantine ntp ntp_request anchor late"


def summary(work):
    for name, assertions, witnesses in (("queue", 24, 13), ("wrap", 0, 3),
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
        ("watchdog", "threshold", "(quiet == 3'h7)", "(quiet == 3'h6)", "gap == due"),
        ("watchdog", "shorten", "recovery <= 400;", "recovery <= 399;", "elapsed <= 400"),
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
        ("queue", "no_deadline", "(sfd_e & late)", "1'b0", "reject_w =="),
        ("queue", "too_early", "(sfd_e & late)", "late", "reject_w =="),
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
        proof.single(top, work, "queue", CUTS, depth=4, horizon=10)
        proof.single(top, work, "queue", CUTS, horizon="64:131", wrap=True)
        proof.single(top, work, "watchdog", "tick", depth=10)
        proof.single(top, work, "watchdog", "tick", horizon="407:410", wrap=True)
        proof.run(work, "compile", ["iverilog", "-g2012", "-s", "rotate", "-o", "rotate",
                                    str(top), str(HERE / "rotate.sv")])
        result = proof.run(work, "rotate", ["vvp", "rotate"])
        rejected = list(controls(work)) if args.mutations else []
    summary(work)
    assert "rotate PASS" in result
    print(result.splitlines()[0])
    for line in rejected:
        print(line)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions required")
    main()
