# SPDX-License-Identifier: Apache-2.0
"""Reuse leap.py and the diagnostic wiring only. Run at repository root."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

root = Path.cwd()
sys.path.insert(0, str(root))
report = root / "docs/reports/rust-review-20261222"
leap = runpy.run_path(str(report / "leap.py"))

# Stop before any Vivado commands. The generated top and the observations
# live in a temporary directory, all transactions are local to Icarus.
wire = (root / "tools/vivado/bringup_debug.tcl").read_text().split("set sources [list")[0]
wire = "\n".join(line for line in wire.splitlines() if not line.startswith(("source ", "set_param ")))
monitor = (report / "leap.sv").read_text().replace("endmodule", """
  always @(posedge `CORE.sync.engine.servo_pulse) $display("EV %0d servo_pulse", $time);
  always @(posedge `CORE.sync.engine.leap_apply.due) $display("EV %0d leap_due", $time);
  always @(posedge `CORE.debug_discipline[18]) $display("EV %0d bit18", $time);
  final $display("flags=%h",{`CORE.debug_step_applied, `CORE.debug_discipline});
endmodule""")

with tempfile.TemporaryDirectory() as tmp:
    directory = Path(tmp)
    (directory / "wire.tcl").write_text(wire)
    (directory / "monitor.sv").write_text(monitor)
    leap["stimulus"](directory / "mii.hex")
    subprocess.run(["tclsh", "wire.tcl", Path(sys.argv[1]).resolve(), ".", "--sfd-latency"], cwd=directory, check=True)
    subprocess.run([
        "iverilog", "-g2012", *leap["servo_startup_flags"](directory / "rtl/arty_top.v"), "-s", "arty_channels_tb", "-s", "observe", "-o", "sim",
        "rtl/arty_top.v", *sorted((root / "rtl/hdl").glob("arty_debug_*.v")), leap["TB"], "monitor.sv",
    ], cwd=directory, check=True)
    results = []
    for li in (0, 1, 2):
        output = subprocess.run(["vvp", "sim", f"+li={li}", "+ticks=5750"], cwd=directory,
                                check=True, text=True, capture_output=True, timeout=90).stdout
        assert "ERROR:" not in output
        flags, = [int(line[6:], 16) for line in output.splitlines() if line.startswith("flags=")]
        observed = "servo_pulse" in output
        bit18 = bool(flags & (1 << 18))
        assert ("leap_due" in output) == bool(li)
        print(f"LI={li} flags={flags:08x} servo_pulse={int(observed)} bit18={int(bit18)}")
        results.append(observed == bit18)
    assert all(results), "Bit 18 should record only commands from the servo"
