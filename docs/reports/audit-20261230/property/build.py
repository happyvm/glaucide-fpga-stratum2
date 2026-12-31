# SPDX-License-Identifier: Apache-2.0
"""Link the existing SyncState test bench and an audit driver outside the checkout."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
work = Path(sys.argv[1]).resolve()
work.mkdir(exist_ok=True, parents=True)
artifacts = subprocess.check_output(
    ["cargo", "build", "--release", "--lib", "--locked", "--offline",
     "-p", "ntp_fpga", "--message-format=json"], text=True, cwd=ROOT)
args = ["rustc", "--edition=2021", "--test", "-O", "-A", "dead_code"]
for obj in map(json.loads, artifacts.splitlines()):
    if obj["reason"] != "compiler-artifact":
        continue
    for filename in obj["filenames"]:
        path = Path(filename)
        if path.suffix not in (".rlib", ".so"):
            continue
        args.append(f"-Ldependency={path.parent}")
        name = obj["target"]["name"]
        if name in ("ntp_fpga", "txhdl", "txhdl_macros", "txhdl_parts"):
            args.extend(["--extern", f"{name}={path}"])
tests = ROOT / "rtl/tests"
shutil.copytree(tests / "support", work / "support", dirs_exist_ok=True)
source = work / "sync_audit.rs"
source.write_text((tests / "sync_state.rs").read_text() + "\n" + (HERE / "probe.rs").read_text())
subprocess.run(args + [source, "-o", work / "probe"], check=True, cwd=work)
