# SPDX-License-Identifier: Apache-2.0
"""Run the reset proof, reachability checks and three negative controls."""
import hashlib
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/reset-20261230/formal"


def run(name, task, source, negative=False):
    work = OUT / name
    work.mkdir(parents=True, exist_ok=True)
    (work / "reset.sv").write_text(source)
    (work / "reset.sby").write_bytes((HERE / "reset.sby").read_bytes())
    with (work / "run.log").open("w") as log:
        proc = subprocess.run(
            ["sby", "-f", "-d", "result", "reset.sby", task],
            cwd=work, stdout=log, stderr=subprocess.STDOUT,
        )
    log = (work / "run.log").read_text()
    expected = "FAIL" if negative else "PASS"
    if proc.returncode != (2 if negative else 0) or f"DONE ({expected}," not in log:
        raise RuntimeError(f"{name} unexpected result, inspect {work}/run.log\n{log[-1000:]}")
    if negative:
        failure = re.search(r"failed assertion .*? at reset.sv:(\d+)\..*? step (\d+)", log)
        if not failure or not (work / "result/engine_0/trace.vcd").is_file():
            raise RuntimeError(f"{name} missing counterexample")
        line = source.splitlines()[int(failure[1]) - 1].strip()
        print(name, "DETECTED", failure[2], line, flush=True)
    elif task == "cover":
        steps = re.findall(r"summary:.*reached cover statement .*? step (\d+)", log)
        if steps != ["366", "712", "736", "790"]:
            raise RuntimeError(f"unexpected reachability steps {steps}")
        print(name, expected, *steps, flush=True)
    else:
        print(name, expected, "abc pdr", flush=True)


def main():
    rtl = (ROOT / "rtl/hdl/arty_reset.v").read_bytes()
    print("arty_reset.v SHA256", hashlib.sha256(rtl).hexdigest(), flush=True)
    body, end, extra = rtl.decode().rpartition("endmodule")
    if not end or extra.strip() or "module arty_reset (" not in body.split("endmodule")[-1]:
        raise RuntimeError("expected arty_reset as the final module")
    monitor = (HERE / "monitor.svh").read_text()
    coverage = (HERE / "coverage.svh").read_text()
    source = body + monitor + "`ifdef REACH\n" + coverage + "`endif\nendmodule\n"
    run("safety", "prove", source)
    run("reach", "cover", source)
    for name, old, new in [
        ("arm_sync", "@(posedge clk_mii or posedge lock_reset)", "@(posedge clk_mii)"),
        ("seen_sync", "@(posedge clk_mii or negedge arm[1])", "@(posedge clk_mii)"),
        ("omit_tx", " || !rx_ready || !tx_ready", " || !rx_ready"),
    ]:
        if source.count(old) != 1:
            raise RuntimeError(f"ambiguous mutation target {name}")
        run(name, "prove", source.replace(old, new), negative=True)


if __name__ == "__main__":
    main()
