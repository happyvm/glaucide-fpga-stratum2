#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound Ethernet and IP stalls on the generated transmit datapath."""

import argparse
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
idle = runpy.run_path(str(HERE.parent / "s01-idle-20270101/prove.py"))
once, run = idle["once"], idle["run"]
model = runpy.run_path(str(HERE.parent / "p02-length-20261231/model.py"))
only, extract, core = [model[key] for key in ("only", "extract", "core")]


def ethernet(top):
    return (
        idle["gaps"](top).rsplit("// SPDX-License-Identifier:", 1)[0]
        + (HERE / "ethernet.svh").read_text()
    )


def arp(top):
    text = top.read_text()
    return cone(
        text,
        extract(text, core),
        {"arp": "t_pay"},
        [("h0", "p0", "arp_t_pay", "selected")],
        (HERE / "arp.svh").read_text(),
    )


def lane(top, f):
    text = top.read_text()
    parent = extract(text, core)
    errors4 = f == "4" and "arty_top_core_unreachable4" in parent
    if f == "4":
        # Check both endpoints of every ready/valid/data link, including
        # the historical direct Echo path when no error producer exists.
        model["P02"]["credits"]["verify_wiring"](text)
        assert errors4 == ("module arty_top_core_unreachable4(" in text)
    h = "1" if f == "4" else "2"
    control = "ic" + f + "p" if errors4 or f == "6" else "ie4p"
    taps = {
        f"uarb{f}": "st pv",
        f"udp{f}_tx": "st:3",
        f"arb{f}": "st gr",
        f"ipv{f}_tx": "st:2 bad r_bad go end_len",
    }
    pairs = [
        (f"uq{f}", f"uy{f}", f"uarb{f}_st", "collect"),
        (f"ut{f}r", f"ut{f}p", "udp_out", "ip_udp"),
        (f"a{f}r", f"a{f}p", f"arb{f}_st", "ip_open"),
        ("h" + h, "p" + h, "ip_open", "selected"),
    ]
    ctrl = f"(arb{f}_st && !arb{f}_gr)"
    if f == "4":
        taps["icmp4"] = "reply active"
        check = "assert (!icmp4_reply || icmp4_active);"
        if errors4:
            taps["unreachable4"] = "sending control_active active tx_st:2"
            pairs.extend(
                [
                    ("ie4r", "ie4p", "icmp4_reply", "unreachable4_control_active"),
                    (
                        "ic4r",
                        "ic4p",
                        "(unreachable4_control_active || unreachable4_sending)",
                        ctrl,
                    ),
                ]
            )
            # A receive completion cannot replace a live error payload.
            check += """
        assert (!unreachable4_active || unreachable4_tx_st==0);
        assert (!(unreachable4_control_active && unreachable4_sending));"""
        else:
            pairs.append(("ie4r", "ie4p", "icmp4_reply", ctrl))
    else:
        taps["icmp6"] = "echo sending"
        taps["unreachable6"] = "sending control_active closed tx_st:2"
        pairs.extend(
            [
                (
                    "ie6r",
                    "ie6p",
                    "(icmp6_echo || icmp6_sending)",
                    "unreachable6_control_active",
                ),
                (
                    "ic6r",
                    "ic6p",
                    "(unreachable6_control_active || unreachable6_sending)",
                    ctrl,
                ),
            ]
        )
        check = "assert (!unreachable6_closed || unreachable6_tx_st==0); assert (!(unreachable6_control_active && unreachable6_sending));"
    mon = (
        (HERE / "family.svh")
        .read_text()
        # An ICMP packet arbiter adds one channel to the Echo path.
        .replace("@D", "1" if errors4 or f == "6" else "0")
        .replace("@CHECK@", check)
        .replace("@ECHO", "icmp4_reply" if f == "4" else "icmp6_echo")
    )
    return cone(
        text,
        parent,
        taps,
        pairs,
        mon.replace("@F", f).replace("@H", h).replace("@C", control),
    )


def cone(text, parent, taps, pairs, monitor):
    defs = ["`undef FORMAL"]
    objects = []
    nets = {}
    driven = set()
    for name, expose in taps.items():
        raw = model["P02"]["instance"](parent, name)
        src = extract(text, core + "_" + name)
        for port, net in re.findall(r"\.(\w+)\((\w+)\)", raw):
            direction, width = only(
                rf"\b(input|output) (?:\[([\d]+):0\] )?{port}\b", src
            )
            assert nets.setdefault(net, width) == width
            if direction == "output":
                assert net not in driven
                driven.add(net)
        for key in expose.split():
            port, _, width = key.partition(":")
            net = name + "_" + port
            nets[net] = str(int(width) - 1) if width else ""
            driven.add(net)
            size = f"[{nets[net]}:0] " if width else ""
            src = once(src, "\n);", f",\n  output {size}tap_{port}\n);")
            src = once(src, "endmodule", f"assign tap_{port}={port};\nendmodule")
            raw = once(raw, "\n  );", f",\n    .tap_{port}({net})\n  );")
        defs.append(src)
        objects.append(raw)
    chan = only(r"^module arty_top_txhdl_chan #.*?^endmodule$", text)
    chan = once(chan, "\n);", ", output [W-1:0] second\n);")
    defs.append(once(chan, "endmodule", "assign second=tail;\nendmodule"))
    equations = []
    for head, pay, origin, sink in pairs:
        for link in (head, pay):
            raw = only(
                rf"^  arty_top_txhdl_chan #\(\.W\((?:\d+)\)\) {link}_chan\(.*?^  \);",
                parent,
            )
            assert ".clk(clk_net)" in raw and ".rst(rst_net)" in raw
            for key in ("tx_ready", "rx_valid"):
                net = link + "_" + key
                assert f".{key}({net})" in raw and net not in driven
                nets[net] = ""
                driven.add(net)
            for key in ("tx_valid", "rx_ready"):
                net = link + "_" + key
                assert f".{key}({net})" in raw
                if sink == "selected" and key == "rx_ready":
                    nets[net] = ""
                else:
                    assert net in driven
            if link == head:
                # Abstract descriptor contents after each compression. The
                # actual handshake and both payload slots remain connected.
                raw = re.sub(r"\.(tx|rx)_data\(\w+\)", r".\1_data()", raw)
                raw = raw.replace(".tx_data()", ".tx_data('0)")
            else:
                assert (
                    f".rx_data({pay}_rx_data)" in raw
                    and f".tx_data({pay}_tx_data)" in raw
                )
                nets[pay + "_free"] = "31"
                raw = once(
                    raw,
                    f".tx_data({pay}_tx_data)",
                    f".tx_data({{{pay}_free,{pay}_tx_data[5:0]}})",
                )
                for net in (pay + "_rx_data", pay + "_tail"):
                    nets[net] = "37"
                    driven.add(net)
                raw = once(raw, "\n  );", f", .second({pay}_tail)\n  );")
            objects.append(raw)
            equations.append(f"assert ({link}_tx_ready || {link}_rx_valid);")
        equations.append(f"""assert (3'd0 + {origin} + ({pay}_rx_valid && {pay}_rx_data[1]) + (!{pay}_tx_ready && {pay}_tail[1])
            == 3'd0 + {sink} + {head}_rx_valid + !{head}_tx_ready);""")
    pins = []
    wires = []
    for net, width in nets.items():
        desc = (f"[{width}:0] " if width else "") + net
        if net in driven:
            wires.append("wire " + desc + ";")
        else:
            pins.append("input " + desc)
    return "\n".join(
        [
            *defs,
            "module drain(\n" + ",\n".join(pins) + "\n);",
            *wires,
            *objects,
            monitor.replace("@BALANCE@", "\n        ".join(equations)),
        ]
    )


def ntp(top, work):
    path = HERE.parent / "p02-length-20261231"
    sys.path.insert(0, str(path))
    prove = runpy.run_path(str(path / "check.py"))["prove"]
    rtl = model["build"](top.read_text())
    tag = "assign invariant = &{"
    rtl = once(
        rtl, tag, (HERE / "ntp.svh").read_text() + tag + "ok_missing4, ok_missing6, "
    )
    # The parent runner prints the original invariant size.
    import contextlib
    import io

    assert len(only(r"assign invariant = .\{([^}]*)\};", rtl).split(",")) == 111
    with contextlib.redirect_stdout(io.StringIO()):
        prove(work, rtl)
    print(work.name, "SAT base and induction PASS (111 predicates)")


def check_failure(folder, model, clause):
    (line,) = [n for n, s in enumerate(model.splitlines(), 1) if clause in s]
    log = (folder / "test/FAIL").read_text()
    assert re.search(rf"failed assertion .*? at store.sv:{line}\.", log)


def main(z, f, s, ipv4_only=False, ipv4_plain=None):
    for name, make, depth in [
        ("arp", arp, 4),
        ("v4", lambda p: lane(p, "4"), 5),
        ("v6", lambda p: lane(p, "6"), 5),
        ("ethernet", ethernet, 5),
    ]:
        if ipv4_only and name != "v4":
            continue
        rtl = make(z)
        assert rtl == make(f)
        if name == "v4" and ipv4_plain:
            assert rtl == make(ipv4_plain)
            print("v4 compact, SFD and plain models identical")
        run(s / name, rtl, depth=depth, unit="drain")
        smt = (s / name / "test/model/design_smt2.smt2").read_text()
        assert "successful proof by k-induction" in (s / name / "test/PASS").read_text()
        count = smt.count("; yosys-smt2-assert ")
        print(name, "assertions", count)
        arbiter = "module arty_top_core_unreachable4(" in rtl
        if name == "v4":
            assert count == (27 if arbiter else 22)
        marker = rtl.rindex("// SPDX-License-Identifier:")
        witness = (
            re.sub(r"^\s*cover \(.*?;", "", rtl[:marker], flags=re.MULTILINE)
            + rtl[marker:]
        )
        if name == "v6":
            witness = (
                witness.rsplit("endmodule", 1)[0] + (HERE / "witness.svh").read_text()
            )
        run(
            s / (name + "_cover"),
            witness,
            "cover",
            28,
            covers=3 if name.startswith("v") else 2,
            unit="drain",
        )
        bad = {
            "ethernet": ("missing_pay[2] || prefix_take[1]", "missing_pay[2]"),
            "v4": ("header_work || waiting_ntp", "header_work"),
            "v6": ("!waiting_control || rx_wait[1]", "!waiting_control"),
            "arp": ("!selected || p0_rx_valid", "!selected || !p0_rx_valid"),
        }
        mutant = once(witness, *bad[name])
        run(s / (name + "_bad"), mutant, "bmc", 10, True, unit="drain")
        if name == "v4":
            check_failure(s / "v4_bad", mutant, "assert (header_work);")
            if arbiter:
                # The previous one-cycle explanation must now fail.
                old = "assert (!waiting_control || rx_wait[0]);"
                mutant = once(witness, "assert (!waiting_control || rx_wait[1]);", old)
                run(s / "v4_delay", mutant, "bmc", 14, True, unit="drain")
                check_failure(s / "v4_delay", mutant, old)
    if ipv4_only:
        return
    for name, top in [("compact", z), ("sfd", f)]:
        ntp(top, s / name)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compact", type=Path)
    parser.add_argument("sfd", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--ipv4-only", action="store_true")
    parser.add_argument("--ipv4-plain", type=Path, help="also compare the plain IPv4 model")
    args = parser.parse_args()
    main(args.compact, args.sfd, args.work, args.ipv4_only, args.ipv4_plain)
