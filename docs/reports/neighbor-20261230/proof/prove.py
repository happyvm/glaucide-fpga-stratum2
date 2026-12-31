#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check ARP and NDP cache lookup, learning and age in the emitted split-clock top."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
PASS = "SAT proof finished - no model found: SUCCESS!"
COVER = "SAT solving finished - model found:"


def extract(source, name):
    (module,) = re.findall(r"^module arty_top_core_" + name + r"\(.*?^endmodule\n", source, re.M | re.S)
    return module


def need_age(module, name):
    expected = {"age_div": 27, **{f"age{i}": 8 for i in range(4)}}
    for reg, width in expected.items():
        pattern = rf"^\s*reg\s+\[{width-1}:0\]\s+{reg}\b"
        if not re.search(pattern, module, re.M):
            raise ValueError(f"{name}: expected {width}-bit {reg}; use --baseline only for the old RTL")
    if not re.search(r"^\s*wire\s+age_tick\b", module, re.M):
        raise ValueError(f"{name}: no age_tick wire")


def run(directory, script, label):
    proc = subprocess.run(["yosys", "-p", script], cwd=directory, text=True,
                          stderr=subprocess.STDOUT, stdout=subprocess.PIPE)
    if proc.returncode:
        raise RuntimeError(f"{label} Yosys error\n{proc.stdout[-1500:]}")
    return proc.stdout


def probe(directory, name, module, baseline):
    print(name, "SHA256", sha256(module.encode()).hexdigest(), flush=True)
    if baseline and "age_div" in module:
        raise ValueError(f"{name}: --baseline requires pre-expiry RTL")
    if not baseline:
        need_age(module, name)
    monitor = (HERE / "cache.vh").read_text()
    (directory / "probe.v").write_text(module.removesuffix("endmodule\n") + monitor + "endmodule\n")
    family = "-DCHECK_ARP" if name == "arp" else ""
    if baseline:
        # Syntax-check the complete candidate monitor without elaborating
        # any missing age signals or substituting a mock implementation.
        run(directory, f"read_verilog -defer -noautowire {family} -DCHECK_AGE probe.v", name)
    aging = "" if baseline else "-DCHECK_AGE"
    script = f"""
read_verilog -noautowire {family} {aging} probe.v
hierarchy -top arty_top_core_{name}
proc
opt_clean -purge
opt_expr
opt_clean -purge
sat -timeout 45 -seq 1 -prove checked_init 1 -show checked_init
setattr -unset init w:*
sat -timeout 45 -seq 1 -prove checked_ports 1 -show checked_ports
sat -timeout 45 -seq 2 -prove checked_step 1 -prove-skip 1 -show checked_step
"""
    cases = ["flush", "overwrite"]
    if not baseline:
        cases += ["expire", "hold", "renew", "learn", "stall", "idle"]
        if name == "arp":
            cases.append("resolve")
    for case in cases:
        script += f"sat -timeout 45 -seq 2 -set-at 2 c_{case} 1 -show c_{case}\n"
    result = run(directory, script, name)
    expected = [PASS] * 3 + [COVER] * len(cases)
    verdicts = [line for line in result.splitlines() if line.startswith("SAT ") and "finished" in line]
    if verdicts != expected or "No constraints for initial state found." not in result:
        raise RuntimeError(f"{name} expected {expected}\ngot {verdicts}\n{result[-1000:]}")
    print(f"{name} init, ports, transition PASS. Local witnesses {', '.join(cases)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("--baseline", action="store_true", help="different contract for pre-expiry RTL")
    args = parser.parse_args()
    print("BASELINE (aging assertions disabled)" if args.baseline else "CANDIDATE (aging required)")
    source = args.top.read_text()
    with tempfile.TemporaryDirectory() as tmp:
        for unit in ("arp", "nbr"):
            probe(Path(tmp), unit, extract(source, unit), args.baseline)


if __name__ == "__main__":
    main()
