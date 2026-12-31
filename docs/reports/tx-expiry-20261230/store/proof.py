#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Outils de preuve locale pour le magasin du profil scindé."""
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
MODULE = "arty_top_core_tx_path_store"


def run(work, name, args, expected=0, *, timeout=220):
    log = work / (name + ".log")
    print(f"{work.name}/{name}", flush=True)
    with log.open("w") as stream:
        result = subprocess.run(args, cwd=work, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
    output = log.read_text()
    if result.returncode != expected:
        raise RuntimeError(f"{log}\n{output[-1300:]}")
    return output


def extract(top):
    module, = re.findall(rf"^module {MODULE}\(.*?(?=^endmodule)", top.read_text(), re.M | re.S)
    return "`undef FORMAL\n" + module


def single(top, work, name, cuts, depth=4, horizon=12, wrap=False):
    folder = work / ({"queue": "wrap", "watchdog": "recovery"}[name] if wrap else name)
    folder.mkdir(exist_ok=True, parents=True)
    text = extract(top) + ("`define WRAP\n" if wrap else "") + (HERE / f"{name}.svh").read_text()
    (folder / "stage.sv").write_text(text)
    cut = " ".join("w:" + net for net in cuts.split())
    (folder / "design.ys").write_text(f"""read_verilog -formal -sv -noautowire stage.sv
hierarchy -top {MODULE}
proc
delete -output w:*
select -assert-count {len(cuts.split())} {cut}
cutpoint {cut}
{"chformal -assert -remove" if wrap else ""}
opt_clean -purge
prep -top {MODULE}
chformal -lower
opt_clean
check -assert
write_smt2 -wires design.smt2
""")
    run(folder, "design", ["yosys", "-Q", "design.ys"])
    modes = [] if wrap else [("base", [], depth), ("induction", ["-i"], depth)]
    for mode, flags, steps in modes + [("cover", ["-c"], horizon)]:
        output = run(folder, mode, ["yosys-smtbmc", "-s", "z3", "--presat", "--noprogress",
                                    *flags, "-t", str(steps), "--dump-vcd", f"{mode}%.vcd",
                                    "design.smt2"])
        assert "Status: PASSED" in output


def crossing(top, work, target="cross"):
    folder = work / target
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "stage.sv").write_text(extract(top) + (HERE / f"{target}.svh").read_text())
    for name, engine in (("prove", "abc pdr"), ("cover", "smtbmc z3")):
        (folder / f"{name}.sby").write_text(f"""[options]
mode {name}
multiclock on
depth {150 if target == "cross" else 24}
{"aigsmt z3" if name == "prove" else ""}
[engines]
{engine}
[script]
read_verilog -formal -sv -noautowire {"-DDIRECTED" if name == "cover" else ""} stage.sv
hierarchy -top {MODULE}
proc
delete -output w:*
{"cutpoint w:have w:hlast w:pending w:reply" if target=="cross" else ""}
opt_clean -purge
prep -top {MODULE}
[files]
stage.sv
""")
        run(folder, name, ["sby", "-f", "-j", "1", f"{name}.sby"])


def controls(work):
    result = []
    for bench, label, old, new, expected in [
        ("watchdog", "short", "recovery <= 400;", "recovery <= 399;", "assert(elapsed <="),
        ("watchdog", "window", "quarantine = (gap | recovering);", "quarantine = gap;",
         "assert(quarantine =="),
        ("queue", "drop_commit", "{{6{1'b0}}, commit}", "7'b0", "assert(stale =="),
        ("queue", "drop_retire", "{{6{1'b0}}, retire}", "7'b0", "assert(stale =="),
        ("queue", "launched", "& (~launched));", "& 1'b1);", "assert(reject_w =="),
        ("queue", "tag", "replies[cookie_wr[5:0]] <=", "replies[cookie_wr[5:0] ^ 6'd1] <=",
         "assert(replies[slot] =="),
    ]:
        source = work / bench
        code = (source / "stage.sv").read_text()
        assert code.count(old) == 1, old
        folder = work / "negative" / label
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "stage.sv").write_text(code.replace(old, new))
        (folder / "design.ys").write_text((source / "design.ys").read_text())
        run(folder, "design", ["yosys", "-Q", "design.ys"])
        log = run(folder, "finding", ["yosys-smtbmc", "-s", "z3", "--presat", "--noprogress",
                  "-t", "12", "--dump-vcd", "trace.vcd", "design.smt2"], expected=1)
        assert "Status: FAILED" in log and (folder / "trace.vcd").stat().st_size
        failures = re.findall(r"Assert failed in .*?: stage.sv:(\d+)\.", log)
        failed, = [code.splitlines()[int(n)-1].strip() for n in failures
                   if expected in code.splitlines()[int(n)-1]]
        result.append(f"contre-exemple {label}, {failed}")
    return result


def summary(work):
    lines = []
    for target, expected, witnesses in [
        ("heartbeat", 5, 3), ("watchdog", 5, 3), ("recovery", 0, 2),
        ("queue", 16, 7), ("wrap", 0, 2), ("capture/work", 30, 5), ("cross", 8, 3)
    ]:
        folder = work / target
        source = (folder / "stage.sv").read_text().splitlines()
        if target in ("queue", "wrap", "watchdog", "recovery"):
            design = (folder / "design.smt2").read_text()
            checks = design.count("; yosys-smt2-assert ")
            if target in ("queue", "watchdog"):
                assert "Status: PASSED" in (folder / "base.log").read_text()
                assert "Temporal induction successful." in (folder / "induction.log").read_text()
            log = (folder / "cover.log").read_text()
            assert "Status: PASSED" in log
            hits = [(line, step) for step, line in re.findall(
                r"Reached cover statement in step (\d+) at .*?: stage.sv:(\d+)\.", log)]
        else:
            for mode in ("prove", "cover"):
                assert (folder / mode / "status").read_text().split()[0] == "PASS"
            design = (folder / "prove/model/design.il").read_text()
            checks = design.count('parameter \\FLAVOR "assert"')
            log = (folder / "cover/logfile.txt").read_text()
            hits = re.findall(r"summary: +reached cover statement .*? at stage.sv:(\d+)\..*? step (\d+)", log)
        assert checks == expected, (target, checks)
        assert len({line for line, step in hits}) == witnesses, hits
        name = target.split("/")[0]
        lines.append(f"{name}, {checks} assertions, {witnesses} témoins")
        for line, step in sorted(hits, key=lambda hit: int(hit[0])):
            lines.append(f"pas {step}, {source[int(line)-1].strip()}")
    return lines
