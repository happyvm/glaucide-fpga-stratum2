# SPDX-License-Identifier: Apache-2.0
"""Verify split32 feedback producers in generated RTL, separately from route."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / "tx-latency-20261230" / "proof"
UNITS = ("arb4", "arb6", "uarb4", "uarb6", "tx_arb", "eth_tx_fcs")


def only(pattern, text):
    matches = re.findall(pattern, text, re.M | re.S)
    if len(matches) != 1:
        raise ValueError(f"{pattern}: {len(matches)} matches")
    return matches[0]


def extract(top, name):
    return only(rf"^module {name}\(.*?^endmodule$", top) + "\n"


def verify_wiring(top):
    core = extract(top, "arty_top_core")
    eth = extract(top, "arty_top_core_eth_tx")

    def ports(name, parent=core, **expected):
        prefix = "arty_top_core" if parent is core else "arty_top_core_eth_tx"
        body = only(rf"^  {prefix}_{name} {name}\(\n(.*?)^  \);", parent)
        expected.update(clk_net="clk_net", rst_net="rst_net")
        for port, wire in expected.items():
            if only(rf"\.{port}\((\w+)\)", body) != wire:
                raise ValueError(f"expected {name}.{port} on {wire}")

    def stream(port, link):
        return {f"{port}_{s}": f"{link}_{s}" for s in ("valid", "ready", "data")}

    def channel(link, source, sink, parent=core):
        body = only(rf"^  arty_top_txhdl_chan #\(\.W\(\d+\)\) {link}_chan\(\n(.*?)^  \);",
                    parent)
        for port, wire in (("clk", "clk_net"), ("rst", "rst_net")):
            if only(rf"\.{port}\((\w+)\)", body) != wire:
                raise ValueError(f"{link}.{port} expected on {wire}")
        for side, endpoint in (("tx", source), ("rx", sink)):
            for signal in ("valid", "ready", "data"):
                wire = only(rf"\.{side}_{signal}\((\w+)\)", body)
                base = f"{link}_{side}_{signal}"
                if wire != base and not (signal == "data" and wire == f"{link}_compact_{side}_data"):
                    raise ValueError(f"{link}.{side}_{signal} connected to {wire}")
            if endpoint:
                instance, port = endpoint.split(".")
                ports(instance, parent, **stream(port, f"{link}_{side}"))

    track = only(r"\.track\((route_tie\d+)\)", core)
    ports("route", poll4="poll4", poll6="poll6", control4="control4", control6="control6",
          arp="arp_grant", finished="finished", reserve="reserve", track=track)
    only(rf"^  assign {track} = 1'b1;$", core)
    channel("rm", "server.reply_meta", "route.meta")
    channel("rp", "server.reply", "route.reply")
    # R02 adds a packet arbiter between IPv4 Echo and the IP dispatcher.
    # Check both links on current images, retain the direct path on old images.
    errors4 = "arty_top_core_unreachable4" in core
    if errors4:
        ports("ipv4_rx", quote4="quote4", mac4="mac4", observe4="observe4", ip="local_ip4")
        ports("unreachable4", prefix="quote4", source_mac="mac4", observe="observe4",
              local_rw="local_ip4")
        channel("ie4r", "icmp4.req", "unreachable4.control_meta")
        channel("ie4p", "icmp4.out_payload", "unreachable4.control_data")
    for family, control, index in (("4", "ic4" if errors4 else "ie4", 1), ("6", "ic6", 2)):
        udp, ip = "uarb" + family, "arb" + family
        tx, enc = f"udp{family}_tx", f"ipv{family}_tx"
        ports(udp, reserve="reserve", poll="poll" + family)
        ports(ip, reserve="reserve", control="control" + family)
        for j, producer in enumerate(("route", "client")):
            pre = "" if j == 0 else "c"
            channel(pre + "q" + family, f"{producer}.req{family}", f"{udp}.r{j}")
            channel(pre + "y" + family, f"{producer}.pay{family}", f"{udp}.p{j}")
        channel("uq" + family, udp + ".req", tx + ".req")
        channel("uy" + family, udp + ".payload", tx + ".payload")
        channel(control + "r", "icmp4.req" if control == "ie4" else
                f"unreachable{family}.icmp_meta", ip + ".r0")
        channel(control + "p", "icmp4.out_payload" if control == "ie4" else
                f"unreachable{family}.icmp_data", ip + ".p0")
        channel(f"ut{family}r", tx + ".ip_req", ip + ".r1")
        channel(f"ut{family}p", tx + ".ip_payload", ip + ".p1")
        channel(f"a{family}r", ip + ".req", enc + ".req")
        channel(f"a{family}p", ip + ".payload", enc + ".payload")
        channel(f"h{index}", enc + ".hdr", f"tx_arb.h{index}")
        channel(f"p{index}", enc + ".out", f"tx_arb.p{index}")
    ports("tx_arb", reserve="reserve", arp="arp_grant")
    channel("h0", "arp.hdr", "tx_arb.h0")
    channel("p0", "arp.out_payload", "tx_arb.p0")
    for link in ("h3", "p3"):
        channel(link, f"idle_{link}.out", f"tx_arb.{link}")
        idle = extract(top, f"arty_top_core_idle_{link}")
        only(r"^  reg off = 1'h0;$", idle)
        only(r"^  assign out_valid = off;$", idle)
        if len(re.findall(r"\boff\b", idle)) != 2:
            raise ValueError(f"unexpected driver of idle_{link}")
    channel("eh", "tx_arb.hdr", "eth_tx.hdr")
    channel("ep", "tx_arb.payload", "eth_tx.pay")
    channel("ef", "eth_tx.out", None)
    ports("eth_tx", finished="finished", body_len="body_len")
    ports("lat", body_rw="body_len")
    ports("prefix", eth, **stream("hdr", "hdr"), **stream("pay", "pay"))
    channel("p", "prefix.out", "bound.inp", eth)
    channel("b", "bound.out", "fcs.inp", eth)
    ports("fcs", eth, finished="finished", body_len="body_len", **stream("out", "out"))


def observer(name):
    if name == "eth_tx_fcs":
        return (HERE / "fcs.svh").read_text()
    if name == "tx_arb":
        return (HERE / "ethernet.svh").read_text()
    udp = name.startswith("uarb")
    extra = PRIOR / "poll.svh" if udp else HERE / "control.svh"
    return (f"localparam F_MASK_ONE = 1'b{int(udp)};\n" +
            (PRIOR / "arb.svh").read_text() + extra.read_text())


def run(folder, name, unit):
    folder.mkdir(exist_ok=True, parents=True)
    checked = unit.removesuffix("endmodule\n") + observer(name) + "\nendmodule\n"
    (folder / "checked.sv").write_text(checked)
    sby = (HERE / "check.sby").read_text().replace("@UNIT@", "arty_top_core_" + name)
    depth = 20 if name == "eth_tx_fcs" else 8
    (folder / "check.sby").write_text(sby.replace("@DEPTH@", str(depth)))
    assumptions = len(re.findall(r"\bassume\s*\(", unit))
    if assumptions != {"tx_arb": 4, "eth_tx_fcs": 3}.get(name, 0):
        raise ValueError(f"unexpected generated assumptions for {name}")
    counts = []
    for task, kind in (("prove", "assert"), ("cover", "cover")):
        with (folder / (task + ".log")).open("w") as log:
            subprocess.run(["sby", "-f", "-j", "1", "check.sby", task], cwd=folder,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        path = folder / ("check_" + task)
        report = ET.parse(path / f"check_{task}.xml")
        cases = report.findall(f".//testcase[@type='{kind.upper()}']")
        expected = len(re.findall(rf"\b{kind}\s*\(", checked))
        if not cases or len(cases) != expected or any(len(case) for case in cases):
            raise ValueError(f"{name}: not all {expected} {kind} verified")
        if task == "cover" and not all((path / c.attrib["tracefile"]).is_file() for c in cases):
            raise ValueError(f"missing cover trace in {path}")
        counts.append(len(cases))
    print(f"{name} {hashlib.sha256(unit.encode()).hexdigest()} "
          f"assert={counts[0]} cover={counts[1]} assume={assumptions}", flush=True)


def mutations(work):
    cases = (
        ("arb4", "offer", "control = t0;", "control = r0_valid;"),
        ("arb6", "wrong", "control = t0;", "control = t1;"),
        ("uarb4", "offer", "poll = (t1 ?", "poll = (r1_valid ?"),
        ("uarb6", "cut", "payload_valid = go;", "payload_valid = go & ~reserve;"),
        ("tx_arb", "offer", "arp = t0;", "arp = h0_valid;"),
        ("tx_arb", "unmask", "q0 = (h0_valid & (~reserve));", "q0 = h0_valid;"),
        ("tx_arb", "cut", "payload_valid = pay_go;", "payload_valid = pay_go & ~reserve;"),
        ("eth_tx_fcs", "lost", "finished = ((fcs | tail1) | abort);", "finished = fcs | tail1;"),
        ("eth_tx_fcs", "early", "finished = ((fcs | tail1) | abort);", "finished = take & inp_data[1];"),
        ("eth_tx_fcs", "abort_len", "body_len = (", "body_len = abort ? 16'd60 : ("),
    )
    for name, label, old, new in cases:
        unit = work / name
        text = (unit / "checked.sv").read_text()
        if text.count(old) != 1:
            raise ValueError(f"{name} {label}: ambiguous mutation")
        dest = work / "mutants" / name / label
        dest.mkdir(exist_ok=True, parents=True)
        (dest / "checked.sv").write_text(text.replace(old, new))
        config = (unit / "check.sby").read_text().replace("mode prove", "mode bmc")
        (dest / "bad.sby").write_text(config)
        result = subprocess.run(["sby", "-f", "-j", "1", "bad.sby", "prove"],
                                cwd=dest, capture_output=True, text=True)
        bad = dest / "bad_prove"
        if (result.returncode == 0 or not (bad / "FAIL").is_file()
                or not (bad / "engine_0/trace.vcd").is_file()
                or f"Assert failed in arty_top_core_{name}:" not in result.stdout):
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
    for path in [args.top, *args.same]:
        top = path.read_text()
        verify_wiring(top)
        for name in UNITS:
            unit = extract(top, "arty_top_core_" + name)
            if modules.setdefault(name, unit) != unit:
                raise ValueError(f"{name} differs in {path}")
        print(f"wiring {hashlib.sha256(top.encode()).hexdigest()} OK", flush=True)
    for name, unit in modules.items():
        run(args.work / name, name, unit)
    if args.mutations:
        mutations(args.work)


if __name__ == "__main__":
    main()
