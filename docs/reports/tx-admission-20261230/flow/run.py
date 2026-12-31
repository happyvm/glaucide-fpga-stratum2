# SPDX-License-Identifier: Apache-2.0
"""Reproduce the local descriptor and end-of-frame obligations of split32."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
FIFO = "arty_top_txhdl_chan"
UNITS = ("udp4_tx", "udp6_tx", "ipv4_tx", "ipv6_tx", "fifo")


def extract(top, name):
    module = FIFO if name == "fifo" else "arty_top_core_" + name
    head = r" #\(parameter W = 1\)" if name == "fifo" else ""
    units = re.findall(rf"^module {module}{head}\(.*?^endmodule$", top, re.S | re.M)
    if len(units) != 1:
        raise ValueError(f"{module}: {len(units)} definitions")
    return module, units[0] + "\n"


def monitor(name):
    if name == "fifo":
        return (HERE / "fifo.svh").read_text(), 6
    v6 = "6" in name
    params = f"localparam F_SHIFT = {8 if v6 else 0};\n"
    if name.startswith("udp"):
        params += ("localparam F_IN = 352, F_OUT = 336;\n" if v6 else
                   "localparam F_IN = 128, F_OUT = 104;\n")
        return params + (HERE / "udp.svh").read_text(), 13
    params += ("localparam F_IN = 336, F_WORDS = 10, F_MAX = 1460, F_TYPE = 16'h86dd;\n"
               if v6 else
               "localparam F_IN = 104, F_WORDS = 5, F_MAX = 65515, F_TYPE = 16'h0800;\n")
    params += ("wire [319:0] f_image = {m_ha,m_hs,m_hd}, f_shift = {ha,hs,hd};\n"
               if v6 else
               "wire [159:0] f_image = {m_ha,m_hb}, f_shift = {ha,hb};\n")
    return params + (HERE / "ip.svh").read_text(), 16


def run(work, name, module, unit, width=0):
    folder = work / (f"fifo{width}" if width else name)
    folder.mkdir(exist_ok=True, parents=True)
    extra, depth = monitor(name)
    text = unit.removesuffix("endmodule\n") + extra + "\nendmodule\n"
    assumptions = len(re.findall(r"\bassume\s*\(", text))
    if assumptions != (0 if width else 3):
        raise ValueError(f"unexpected assumptions for {name}")
    params = f"chparam -set W {width} {module}" if width else ""
    sby = (HERE / "check.sby").read_text().replace("@UNIT@", module)
    (folder / "checked.sv").write_text(text)
    (folder / "check.sby").write_text(sby.replace("@PARAMETER@", params)
                                     .replace("@DEPTH@", str(depth)))
    counts = []
    tasks = [("prove", "assert", text), ("cover", "cover", text)]
    if name.startswith("udp"):
        v6 = "6" in name
        bench = (HERE / "train.sv").read_text().replace("@UNIT@", module)
        bench = bench.replace("@IN@", "352" if v6 else "128")
        bench = bench.replace("@OUT@", "336" if v6 else "104")
        bench = bench.replace("@SHIFT@", "8" if v6 else "0")
        bench = bench.replace("@LOCAL@", "" if v6 else ".local_ip(32'd0),")
        (folder / "train.sv").write_text(bench)
        tasks.append(("train", "cover", bench))
    for task, kind, source in tasks:
        with (folder / (task + ".log")).open("w") as log:
            subprocess.run(["sby", "-f", "-j", "1", "check.sby", task], cwd=folder,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        path = folder / ("check_" + task)
        report = ET.parse(path / f"check_{task}.xml")
        cases = report.findall(f".//testcase[@type='{kind.upper()}']")
        expected = len(re.findall(rf"\b{kind}\s*\(", source))
        if not cases or len(cases) != expected or any(len(case) for case in cases):
            raise ValueError(f"{name}: not all {expected} {kind} verified")
        if kind == "cover" and not all((path / c.attrib["tracefile"]).is_file() for c in cases):
            raise ValueError(f"missing cover trace in {path}")
        counts.append(len(cases))
    print(f"{folder.name} {hashlib.sha256(unit.encode()).hexdigest()} "
          f"assert={counts[0]} cover={sum(counts[1:])} assume={assumptions}", flush=True)


def mutations(work):
    cases = (
        ("udp4_tx", "lost", "ip_req_valid = send_q;", "ip_req_valid = send_q & ~abort;"),
        ("udp6_tx", "twice", "ip_req_valid = send_q;", "ip_req_valid = send_q | (is_out & ip_req_ready);"),
        ("udp6_tx", "ignore_abort", "(o_last & abort)", "1'b0"),
        ("ipv4_tx", "lost", "hdr_valid = take_h;", "hdr_valid = take_h & ~r_bad;"),
        ("ipv6_tx", "duplicate", "hdr_valid = take_h;", "hdr_valid = take_h | (is_drain & hdr_ready);"),
        ("ipv4_tx", "early_release", "st <= (bad ? 2'b11 : 2'b10);", "st <= (bad ? 2'b00 : 2'b10);"),
        ("fifo38", "overwrite", "head <= tail_v ? tail : tx_data;", "head <= tx_data;"),
        ("fifo38", "overflow", "tx_ready = ~tail_v;", "tx_ready = 1'b1;"),
    )
    for name, label, old, new in cases:
        clean = work / name
        text = (clean / "checked.sv").read_text()
        if text.count(old) != 1:
            raise ValueError(f"{name} {label}: ambiguous mutation")
        dest = work / "mutants" / name / label
        dest.mkdir(exist_ok=True, parents=True)
        mutant = text.replace(old, new)
        if not name.startswith("fifo"):
            # Only the negative checks use a continuously available sink
            # and deliberately malformed packets, never the main induction.
            ready = ("ip_req_ready && ip_payload_ready" if name.startswith("udp")
                     else "hdr_ready && out_ready")
            driver = ("always @(posedge clk_net) assume (!rst_net && req_valid && "
                      "req_data == 0 && payload_valid && payload_data == 38'h3f && "
                      f"{ready});\n")
            mutant = mutant.removesuffix("endmodule\n") + driver + "endmodule\n"
        (dest / "checked.sv").write_text(mutant)
        config = (clean / "check.sby").read_text().replace("mode prove", "mode bmc")
        config = config.replace("prove: depth 4", "prove: depth 15")
        (dest / "bad.sby").write_text(config)
        result = subprocess.run(["sby", "-f", "-j", "1", "bad.sby", "prove"],
                                cwd=dest, capture_output=True, text=True)
        proof = dest / "bad_prove"
        if (result.returncode == 0 or not (proof / "FAIL").is_file()
                or not (proof / "engine_0/trace.vcd").is_file()
                or "Assert failed in arty_top" not in result.stdout):
            raise RuntimeError(f"{name} {label}: missing counterexample")
        print(f"{name} {label} rejected", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--same", type=Path, action="append", default=[])
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    modules = {}
    widths = set()
    for path in [args.top, *args.same]:
        top = path.read_text()
        for name in UNITS:
            unit = extract(top, name)
            if modules.setdefault(name, unit) != unit:
                raise ValueError(f"{name} differs in {path}")
        links = re.findall(r"^  arty_top_txhdl_chan #\(\.W\((\d+)\)\) "
                           r"(q[46]|uq[46]|ut[46]r|a[46]r|h[12]|eh|ep)_chan\(",
                           top, re.M)
        if len(links) != 12 or len({name for _, name in links}) != 12:
            raise ValueError("unexpected descriptor channels")
        widths.update(int(size) for size, _ in links)
        print(f"top {hashlib.sha256(top.encode()).hexdigest()}", flush=True)
    for name, (module, unit) in modules.items():
        for width in sorted(widths) if name == "fifo" else [0]:
            run(args.work, name, module, unit, width)
    if args.mutations:
        mutations(args.work)


if __name__ == "__main__":
    main()
