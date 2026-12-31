# SPDX-License-Identifier: Apache-2.0
"""Isolated generated TX MAC. Check the physical launch and its marker."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent


def extract(path):
    mac, = re.findall(r"^module arty_top_mii_tx\(.*?^endmodule\n", path.read_text(), re.M | re.S)
    return mac


def put(root, mac, early, free_cover=False):
    root.mkdir(exist_ok=True, parents=True)
    tag = f"localparam F_EARLY = 1'b{int(early)};\n"
    rtl = mac.removesuffix("endmodule\n") + tag + (HERE / "launch.svh").read_text() + "endmodule\n"
    if re.search(r"\bassume\s*\(", rtl):
        raise ValueError("unexpected assumption")
    (root / "checked.sv").write_text(rtl)
    recipe = (HERE / "launch.sby").read_text()
    if free_cover:
        recipe = recipe.replace("cover: depth 92", "cover: depth 92\ncover: skip 84")
        recipe = recipe.replace("cover: read_verilog -formal -sv -noautowire witness.sv\n", "")
        recipe = recipe.replace("cover: prep -top launch_witness -flatten", "cover: prep -top arty_top_mii_tx")
        recipe = recipe.replace("cover: witness.sv\n", "")
    else:
        (root / "witness.sv").write_bytes((HERE / "witness.sv").read_bytes())
    (root / "launch.sby").write_text(recipe)
    return rtl


def verify(root, rtl):
    for task, kind in (("prove", "ASSERT"), ("cover", "COVER")):
        subprocess.run(["sby", "-f", "-j", "1", "launch.sby", task], cwd=root, check=True)
        run = root / f"launch_{task}"
        xml = ET.parse(run / f"launch_{task}.xml")
        cases = xml.findall(f".//testcase[@type='{kind}']")
        count = len(re.findall(rf"\b{kind.lower()}\s*\(", rtl))
        il = (run / "model/design.il").read_text()
        if not (run / "PASS").is_file() or count == 0 or il.count(
            f'parameter \\FLAVOR "{kind.lower()}"'
        ) != count:
            raise ValueError(f"{run} did not retain all {count} {kind} properties")
        if kind == "COVER":
            if len(cases) != count or any(len(case) for case in cases):
                raise ValueError(f"{run} incomplete coverage")
            for case in cases:
                if not (run / case.attrib["tracefile"]).is_file():
                    raise ValueError("missing witness")
        else:
            # ABC PDR reports one joint status in JUnit. Check all
            # assertions made it into the AIGER bad-property vector.
            with (run / "model/design_aiger.aig").open("rb") as stream:
                header = stream.readline().split()
            if header[0] != b"aig" or int(header[6]) != count:
                raise ValueError(f"unexpected AIGER bad-property count {header}")
        print(f"PASS {kind} {count}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--registered", action="store_true", help="legacy registered SFD port")
    parser.add_argument("--same", type=Path, action="append", default=[])
    parser.add_argument("--free-cover", action="store_true", help="unconstrained cover inputs, slower")
    args = parser.parse_args()
    mac = extract(args.top)
    for path in args.same:
        if extract(path) != mac:
            raise ValueError(f"{path} differs from {args.top}")
    print("MAC SHA256", hashlib.sha256(mac.encode()).hexdigest(), flush=True)
    checked = put(args.work, mac, not args.registered, args.free_cover)
    verify(args.work, checked)


if __name__ == "__main__":
    main()
