#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the SYS head refresh before the split-store SFD event."""
import argparse
import contextlib
import hashlib
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "tx-expiry-20261230" / "store"))
import proof

proof.HERE = HERE


def run(folder, code, mode):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "stage.sv").write_text(code)
    config = f"""[options]
mode {mode}
multiclock on
depth 48
{"expect fail" if mode == "bmc" else ""}
[engines]
{"abc pdr" if mode == "prove" else "smtbmc z3"}
[script]
read_verilog -formal -sv -noautowire stage.sv
hierarchy -top {proof.MODULE}
proc
delete -output w:*
select -assert-count 5 w:have w:hlast w:full w:expire w:cookie_full
cutpoint w:have w:hlast w:full w:expire w:cookie_full
opt_clean -purge
prep -top {proof.MODULE}
[files]
stage.sv
"""
    (folder / f"{mode}.sby").write_text(config)
    proof.run(folder, mode, ["sby", "-f", "-j", "1", f"{mode}.sby"])


def controls(work, code):
    cases = [
        ("raw_toggle", "assign sfd_e = (sf2 ^ sf3);", "assign sfd_e = (t_sfd ^ sf1);"),
        ("no_ack", "(ak2 == par_w)", "1'b1"),
        ("no_commit", "if (start) assume(present);", "if (start) assume(1'b1);"),
    ]
    for label, before, after in cases:
        assert code.count(before) == 1, label
        folder = work / label
        variant = code.replace(before, after)
        run(folder, variant, "bmc")
        assert (folder / "bmc/status").read_text().split()[0] == "FAIL"
        assert (folder / "bmc/engine_0/trace.vcd").stat().st_size
        log = (folder / "bmc.log").read_text()
        lines = re.findall(r"Assert failed in .*?: stage.sv:(\d+)\.", log)
        failures = [variant.splitlines()[int(n)-1].strip() for n in lines]
        assert "assert(readable);" in failures, (label, failures)
        yield f"{label} rejected: assert(readable);"


def summary(work):
    folder = work / "present"
    design = (folder / "design.smt2").read_text()
    assert design.count("; yosys-smt2-assert ") == 3
    assert design.count("; yosys-smt2-assume ") == 0
    assert "Status: PASSED" in (folder / "base.log").read_text()
    assert "Temporal induction successful." in (folder / "induction.log").read_text()
    log = (folder / "cover.log").read_text()
    hits = re.findall(r"Reached cover statement in step (\d+) at .*?: stage.sv:(\d+)\.", log)
    assert len({line for step, line in hits}) == 3, hits
    print("present PASS assert=3 assume=0 cover=3")
    source = (folder / "stage.sv").read_text().splitlines()
    for step, line in sorted(hits, key=lambda x: int(x[1])):
        print(f"  {step} {source[int(line)-1].strip()}")
    rtl = (work / "prove/model/design.il").read_text()
    assert rtl.count('parameter \\FLAVOR "assert"') == 6
    assert rtl.count('parameter \\FLAVOR "assume"') == 2
    with (work / "prove/model/design_aiger.aig").open("rb") as stream:
        assert stream.readline().split()[6:8] == [b"6", b"2"]
    assert "engine_0 (abc pdr) returned PASS" in (work / "prove/PASS").read_text()
    assert (work / "cover/status").read_text().split()[0] == "PASS"
    hits = re.findall(r"at stage.sv:(\d+)\..*? step (\d+)", (work / "cover/PASS").read_text())
    assert len({line for line, step in hits}) == 4, hits
    assert len(list((work / "cover/engine_0").glob("trace*.vcd"))) >= 1
    print("read PASS assert=6 assume=2 cover=4")
    source = (work / "stage.sv").read_text().splitlines()
    for line, step in sorted(hits, key=lambda x: int(x[0])):
        print(f"  {step} {source[int(line)-1].strip()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--same", type=Path, action="append", default=[])
    args = parser.parse_args()
    work = args.work.resolve()
    module = proof.extract(args.top)
    for path in [args.top, *args.same]:
        assert proof.extract(path) == module, path
        print("top", hashlib.sha256(path.read_bytes()).hexdigest())
    src = module + (HERE / "read.svh").read_text()
    with contextlib.redirect_stdout(sys.stderr):
        proof.single(args.top, work, "present", "ok_e bad_e full", depth=3, horizon=5)
        run(work, src, "prove")
        run(work, src, "cover")
        rejected = list(controls(work, src))
    summary(work)
    for result in rejected:
        print(result)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions required")
    main()
