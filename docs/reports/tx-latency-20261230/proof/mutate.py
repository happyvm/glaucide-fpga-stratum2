# SPDX-License-Identifier: Apache-2.0
"""Require reachable failures on mutated copies of the checked modules."""
from pathlib import Path
import subprocess
import sys

ROUTE = (
    ("short", "9'b010100000", "9'd159"),
    ("stall", "if (held) begin", "if (held && go) begin"),
    ("renew", "hold <= (hold - 9'h1);",
     "hold <= take ? 9'd160 : (hold - 9'h1);"),
    ("early", "assign reserve = held;", "assign reserve = held || take;"),
    ("late_poll", "delay <= ahead;", "delay <= poll_wait;"),
    ("forget", "new_poll : poll_wait", "new_poll : 8'd0"),
    ("skip_count", "(ahead - 8'h1)", "ahead"),
    ("freeze", "if (delayed) begin", "if (delayed && go) begin"),
    ("bypass", "& (~delayed)", "& 1'b1"),
)
COMMON = (
    ("preempt", "if (end_w) begin", "if (end_w || reserve) begin"),
    ("freeze", "assign go = ((is_pay & pv) & payload_ready);",
     "assign go = is_pay && pv && payload_ready && !reserve;"),
    ("corrupt", "assign payload_data = ob;", "assign payload_data = ob ^ 38'd1;"),
)
IP = COMMON + (
    ("unmask", "assign q0 = (r0_valid & (~reserve));", "assign q0 = r0_valid;"),
)
UDP = COMMON + (
    ("unmask", "assign q1 = (r1_valid & (~reserve));", "assign q1 = r1_valid;"),
    ("false_poll", "assign poll = (t1 ?", "assign poll = (r1_valid ?"),
    ("wrong_budget", "8'b11000000", "8'd64"),
)


def main(root):
    for name in ("route", "arb4", "arb6", "uarb4", "uarb6"):
        unit = root / name
        tasks = ["prove", "cover"] + (["expire"] if name == "route" else [])
        cases = ROUTE if name == "route" else (UDP if name.startswith("uarb") else IP)
        for task in tasks:
            path = unit / f"check_{task}"
            if not (path / "PASS").is_file() or (
                (path / "src/checked.sv").read_bytes() != (unit / "checked.sv").read_bytes()
            ):
                raise ValueError(f"run.py must pass first for {name} {task}")
        src = (unit / "checked.sv").read_text()
        cfg = (unit / "check.sby").read_text().replace("mode prove", "mode bmc")
        cfg = cfg.replace("prove: depth 4", "prove: depth 6")
        for label, old, new in cases:
            if src.count(old) != 1:
                raise ValueError(f"ambiguous {name}.{label}")
            folder = root / "mutants" / name / label
            folder.mkdir(exist_ok=True, parents=True)
            (folder / "checked.sv").write_text(src.replace(old, new))
            (folder / "bad.sby").write_text(cfg)
            run = subprocess.run(["sby", "-f", "-j", "1", "bad.sby", "prove"],
                                 cwd=folder, text=True, capture_output=True, timeout=60)
            proof = folder / "bad_prove"
            if (not run.returncode or not (proof / "FAIL").is_file()
                    or not (proof / "engine_0/trace.vcd").is_file()
                    or f"Assert failed in arty_top_core_{name}:" not in run.stdout):
                raise RuntimeError(f"{name}.{label}\n{run.stdout[-1800:]}\n{run.stderr}")
            print(f"{name}.{label} detected", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
