#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the RefID graph in both emitted modules, without changing the source files."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
WITNESSES = {
    "selection": ("chain", "cycle", "missing", "alias", "purge"),
    "filter": ("stall", "purge", "change"),
}
MUTANTS = {
    "selection": {
        "seed": ("pending_refs <= 4'b1111;", "pending_refs <= 4'b1110;"),
        "missing": ("assign multiple = (n_en >= 3'h2);", "assign multiple = 1'b0;"),
        "late": ("el0 <= (el_new & (~block0));", "el0 <= (el_new & (~pending_refs[0]));"),
        "retain": ("if (((tk2 | advance) | (dist_end & block2))) begin\n        refs2 <=",
                   "if ((tk2 | advance)) begin\n        refs2 <="),
    },
    "filter": {
        "forget": ("pending_refs <= next_pending;", "pending_refs <= 0;"),
        "reuse": ("initialized <= (initialized & (~pending_refs));", "initialized <= initialized;"),
        "no_restart": ("(circular | (refs != old_refs))", "circular"),
    },
}
SUCCESS = "SAT proof finished - no model found: SUCCESS!"
FAILURE = "SAT proof finished - model found: FAIL!"
COVERED = "SAT solving finished - model found:"


def extract(rtl, name):
    (module,) = re.findall(r"^module arty_top_core_sync_engine_" + name +
                           r"\(.*?^endmodule\n", rtl, re.M | re.S)
    return module


def check(work, module, name, mutation=None):
    if mutation:
        original, changed = MUTANTS[name][mutation]
        if module.count(original) != 1:
            raise ValueError(f"{name}.{mutation}: unexpected mutation site")
        module = module.replace(original, changed)
    monitor = (HERE / f"{name}.vh").read_text()
    source = module.removesuffix("endmodule\n") + monitor + "\nendmodule\n"
    (work / "probe.v").write_text(source)
    script = f"""
read_verilog -noautowire probe.v
hierarchy -top arty_top_core_sync_engine_{name}
proc
memory_map
delete -output o:*
opt_clean -purge
opt_expr
opt_clean -purge
"""
    # Test the RTL initial values, then free the whole starting state.
    if not mutation:
        script += "sat -timeout 60 -seq 1 -prove checked_reset 1\n"
    script += """
setattr -unset init w:*
sat -timeout 60 -seq 2 -prove checked 1 -prove-skip 1 -show checked
"""
    if not mutation:
        for case in WITNESSES[name]:
            script += (f"sat -timeout 60 -seq 2 -set-at 2 c_{case} 1 "
                       f"-show c_{case}\n")
    process = subprocess.run(["yosys", "-p", script], cwd=work, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    result = process.stdout
    expected = [FAILURE] if mutation else [SUCCESS, SUCCESS] + [COVERED] * len(WITNESSES[name])
    verdicts = [line for line in result.splitlines() if line.startswith("SAT ") and "finished" in line]
    if (process.returncode or verdicts != expected or
            "No constraints for initial state found." not in result):
        raise RuntimeError(f"{name} {mutation}: {verdicts}\n{result[-2000:]}")
    if mutation:
        print(f"{name}.{mutation} DETECTED", flush=True)
    else:
        print(f"{name} initial PASS, transition PASS, witnesses {', '.join(WITNESSES[name])}",
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("--compare", type=Path, help="require identical modules in a second profile")
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    source = args.top.read_text()
    comparison = args.compare.read_text() if args.compare else None
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "graph.vh").write_bytes((HERE / "graph.vh").read_bytes())
        for name in WITNESSES:
            module = extract(source, name)
            if comparison is not None and extract(comparison, name) != module:
                raise ValueError(f"{name}: profiles differ")
            print(f"{name} SHA256 {sha256(module.encode()).hexdigest()}", flush=True)
            check(work, module, name)
            if args.mutations:
                for mutation in MUTANTS[name]:
                    check(work, module, name, mutation)


if __name__ == "__main__":
    main()
