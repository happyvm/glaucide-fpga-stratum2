# SPDX-License-Identifier: Apache-2.0
"""Prove the generated reservation, UDP and IP arbiters with their original checks."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
UNITS = ("arb4", "arb6", "uarb4", "uarb6", "route")


def extract(text, name):
    parts = re.findall(rf"^module {name}\(.*?^endmodule$", text, re.M | re.S)
    if len(parts) != 1:
        raise ValueError(f"{name} has {len(parts)} definitions")
    return parts[0] + "\n"


def verify_ports(core, name):
    instance = re.findall(rf"^  arty_top_core_{name} {name}\(\n(.*?)^  \);",
                          core, re.M | re.S)
    if len(instance) != 1:
        raise ValueError(f"{name} instance missing or ambiguous")
    ports = dict(re.findall(r"\.(\w+)\((\w+)\)", instance[0]))
    expected = {"clk_net": "clk_net", "rst_net": "rst_net", "reserve": "reserve"}
    if name == "route":
        expected.update(poll4="poll4", poll6="poll6")
        for port in ("data", "valid", "ready"):
            expected[f"meta_{port}"] = f"rm_rx_{port}"
            expected[f"reply_{port}"] = f"rp_rx_{port}"
            for family in ("4", "6"):
                expected[f"req{family}_{port}"] = f"q{family}_tx_{port}"
                expected[f"pay{family}_{port}"] = f"y{family}_tx_{port}"
    else:
        family = name[-1]
        if name.startswith("uarb"):
            expected["poll"] = f"poll{family}"
            sources = ((f"q{family}", f"y{family}"), (f"cq{family}", f"cy{family}"))
        else:
            control = "ie4" if family == "4" else "ic6"
            sources = ((control + "r", control + "p"), (f"ut{family}r", f"ut{family}p"))
        for source, links in enumerate(sources):
            for channel, link in zip(("r", "p"), links):
                for port in ("data", "valid", "ready"):
                    expected[f"{channel}{source}_{port}"] = f"{link}_rx_{port}"
    for key, value in expected.items():
        if ports.get(key) != value:
            raise ValueError(f"unexpected {name}.{key} connection")


def verified(folder, task, expected):
    work = folder / f"check_{task}"
    kind = "ASSERT" if task == "prove" else "COVER"
    xml = ET.parse(work / f"check_{task}.xml")
    cases = xml.findall(f".//testcase[@type='{kind}']")
    if len(cases) != expected or any(len(case) for case in cases):
        raise ValueError(f"{work} did not verify all {expected} {kind} properties")
    if kind == "COVER" and not all((work / case.attrib["tracefile"]).is_file()
                                   for case in cases):
        raise ValueError(f"missing cover traces in {work}")


def run(folder, name, unit, tasks):
    folder.mkdir(exist_ok=True, parents=True)
    if name == "route":
        observer = (HERE / "route.svh").read_text()
        (folder / "expiry.sv").write_bytes((HERE / "expiry.sv").read_bytes())
    else:
        udp = name.startswith("uarb")
        observer = f"localparam F_MASK_ONE = 1'b{int(udp)};\n"
        observer += (HERE / "arb.svh").read_text()
        if udp:
            observer += (HERE / "poll.svh").read_text()
    checked = unit.removesuffix("endmodule\n") + observer + "\nendmodule\n"
    if re.search(r"\bassume\s*\(", checked):
        raise ValueError("unexpected assumption")
    (folder / "checked.sv").write_text(checked)
    sby = (HERE / "check.sby").read_text().replace("@UNIT@", f"arty_top_core_{name}")
    (folder / "check.sby").write_text(sby)
    for task in tasks:
        subprocess.run(["sby", "-f", "-j", "1", "check.sby", task],
                       cwd=folder, check=True)
    counts = [len(re.findall(rf"\b{kind}\s*\(", checked)) for kind in ("assert", "cover")]
    verified(folder, "prove", counts[0])
    verified(folder, "cover", counts[1])
    if "expire" in tasks:
        deep = (HERE / "expiry.sv").read_text().count("cover (")
        verified(folder, "expire", deep)
        counts[1] += deep
    print(f"{name}  {hashlib.sha256(unit.encode()).hexdigest()}  "
          f"{counts[0]} assertions, {counts[1]} covers", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--same", type=Path, action="append", default=[],
                        help="also check ports and module identity on this profile")
    args = parser.parse_args()
    units = {}
    for path in [args.top, *args.same]:
        text = path.read_text()
        core = extract(text, "arty_top_core")
        for name in UNITS:
            verify_ports(core, name)
            unit = extract(text, f"arty_top_core_{name}")
            if units.setdefault(name, unit) != unit:
                raise ValueError(f"{path} differs from {args.top} for {name}")
    for name, unit in units.items():
        tasks = ["prove", "cover"] + (["expire"] if name == "route" else [])
        run(args.work / name, name, unit, tasks)


if __name__ == "__main__":
    main()
