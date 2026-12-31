#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Mutate private copies of the emitted ARP and NDP caches. Require exact SAT verdicts."""
import argparse
from hashlib import sha256
import importlib.util
from pathlib import Path
import re
import sys
import tempfile


FAIL = "SAT proof finished - model found: FAIL!"
MUTATIONS = {
    # original text, replacement, local precondition, observed bit or byte, expected faulty value
    "increment": (
        "age0 + 8'b00000001", "age0 + 8'b00000010",
        "mon_live == 1 && mon_write == 0 && !mon_learn && ip0 != 0 && mac0 != 0",
        "age0", 128,
    ),
    "visibility": (
        "assign fresh1 = (v1 & (~age1[7]));", "assign fresh1 = v1;",
        "mon_live == 2 && mon_write == 0 && !mon_learn && ip1 != 0 && mac1 != 0 "
        "&& mon_query && lookup_data == ip1",
        "mon_payload[48]", 1,
    ),
    "renewal": (
        "age2 <= ((flush | w2) ?", "age2 <= ((flush | (w2 & ~age_tick)) ?",
        "mon_live == 4 && mon_write == 4 && mon_write_ip == ip2 && ip2 != 0 && "
        "mac2 != 0 && mon_write_mac != 0 && mon_write_mac != mac2 && rr == 0",
        "age2", 128,
    ),
}


def sat_query(prop, context=""):
    depth = 2 if prop == "checked_step" else 1
    skip = " -prove-skip 1" if depth == 2 else ""
    return f"sat -timeout 45 -seq {depth}{skip} {context} -prove {prop} 1 -show {prop}\n"


def evaluate(prove, module, unit, case=None):
    label = f"{unit}.{case or 'original'}"
    monitor = (prove.HERE / "cache.vh").read_text()
    family = "-DCHECK_ARP" if unit == "arp" else ""
    script = f"""
read_verilog -noautowire {family} -DCHECK_AGE probe.v
hierarchy -top arty_top_core_{unit}
proc
opt_clean -purge
opt_expr
opt_clean -purge
"""
    script += sat_query("checked_init")
    script += "setattr -unset init w:*\n"
    script += sat_query("checked_ports")
    script += sat_query("checked_step")
    expected = [prove.PASS] * 3
    if case:
        old, new, precondition, observed, faulty = MUTATIONS[case]
        if module.count(old) != 1:
            raise ValueError(f"{label}: expected exactly one occurrence of {old!r}")
        module = module.replace(old, new)
        ports = case == "visibility"
        target = "checked_ports" if ports else "checked_step"
        expected[1 if ports else 2] = FAIL
        if ports and unit == "arp":
            precondition += " && resolve_valid && resolve_data == ip1 && !wait_rw && !tx_st && !req_pend"
        monitor += f"""
  (* keep *) wire mon_case = !rst_net && !flush && age_div == 27'd49999999 &&
      age0 == 126 && age1 == 128 && age2 == 128 && age3 == 0 &&
      ({precondition});
  (* keep *) wire [7:0] mon_observed = {observed};
"""
        # A second counterexample must also exist at the exact legal age
        # and collision conditions. Read the resulting value from the model.
        script += sat_query(target, "-set-at 1 mon_case 1 -show mon_observed")
        expected.append(FAIL)
        if ports and unit == "arp":
            # The same stale hit suppresses a requested ARP resolution.
            expected[2] = FAIL
            script += sat_query("checked_step", "-set-at 1 mon_case 1 -show mon_observed -show req_pend")
            expected.append(FAIL)
    with tempfile.TemporaryDirectory(prefix=f"{label}-") as tmp:
        directory = Path(tmp)
        source = module.removesuffix("endmodule\n") + monitor + "endmodule\n"
        (directory / "probe.v").write_text(source)
        result = prove.run(directory, script, label)
    verdicts = [line for line in result.splitlines() if line.startswith("SAT ") and "finished" in line]
    if verdicts != expected or "No constraints for initial state found." not in result:
        raise RuntimeError(f"{label} expected {expected}\ngot {verdicts}\n{result[-1200:]}")
    if not case:
        print(f"{label} init, ports, transition PASS. SHA256 {sha256(module.encode()).hexdigest()}", flush=True)
        return
    step = 1 if ports else 2
    tail = result.rsplit(FAIL, 1)[-1]
    matches = re.findall(rf"^\s*{step}\s+\\mon_observed\s+(\d+)\s+", tail, re.M)
    if matches != [str(faulty)]:
        raise RuntimeError(f"{label} expected {observed}={faulty}, got {matches}\n{tail[-1200:]}")
    extra = ""
    if ports and unit == "arp":
        if not re.search(r"^\s*2\s+\\req_pend\s+0\s+", tail, re.M):
            raise RuntimeError(f"{label} missing failed resolution\n{tail[-1200:]}")
        extra = ". checked_step free + constrained. Step 2, req_pend=0"
    print(f"{label} DETECTED {target} free + constrained. Step {step}, {observed}={faulty}{extra}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    sibling = Path(__file__).resolve().parent
    parser.add_argument("--proof-dir", type=Path, default=sibling)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("cache_probes", args.proof_dir / "prove.py")
    prove = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prove)
    source = args.top.read_text()
    for unit in ("arp", "nbr"):
        module = prove.extract(source, unit)
        prove.need_age(module, unit)
        evaluate(prove, module, unit)
        for case in MUTATIONS:
            evaluate(prove, module, unit, case)


if __name__ == "__main__":
    main()
