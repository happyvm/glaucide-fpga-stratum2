#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local ND admission, transfer, first use and expiry on two generated tops."""

import hashlib
import os
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parents[2] / "p02-top-20261231/check.py"))
run, only, extract = (prior[k] for k in ("run", "only", "extract"))


def monitor(name):
    return (HERE / (name + ".svh")).read_text()


def link_models(text):
    parent = extract(text, "arty_top_core")
    # Check that the generated learning channel connects the intended ports.
    for block, side in (("icmp6", "tx"), ("nbr", "rx")):
        body = prior["instance"](parent, block)
        for pin in ("data", "ready", "valid"):
            assert f".learn_{pin}(ndl_{side}_{pin})" in body
        for pin in ("clk_net", "rst_net"):
            assert f".{pin}({pin})" in body
    raw = only(r"^module arty_top_txhdl_chan #.*?^endmodule$", text) + "\n"
    channel = only(
        r"^  arty_top_txhdl_chan #\(\.W\(178\)\) ndl_chan\(.*?^  \);", parent
    )
    for pin in ("data", "ready", "valid"):
        for side in ("tx", "rx"):
            assert f".{side}_{pin}(ndl_{side}_{pin})" in channel
    assert ".clk(clk_net), .rst(rst_net)" in channel
    yield "channel", "f_ndl", raw, monitor("channel").replace("// @CHANNEL@", channel)

    rx = extract(text, "arty_top_core_ipv6_rx")
    unit = "arty_top_core_ipv6_rx_core"
    raw = extract(text, unit).split("endmodule")[0]
    cfg = extract(text, "arty_top_core_cfg")
    ll = only(r"assign local_ll = (128'b[01]+);", cfg)
    gua = only(r"assign local_gua = (128'b[01]+);", cfg)
    assert ll[-24:] == only(r"assign sn_low = 24'b([01]+);", cfg)
    # The combinational width adapter retains the upper 417 descriptor bits.
    mi = extract(text, "arty_top_core_ipv6_rx_mi")
    body = only(r"assign out_data = ([^;]+);", mi)
    assert re.fullmatch(r"(?:[{}, ]|inp_data\[\d+(?::\d+)?\])+", body)
    bits = re.findall(r"inp_data\[(\d+)(?::(\d+))?\]", body)
    order = [i for h, l in bits for i in range(int(h), int(l or h) - 1, -1)]
    assert order == list(range(487, 70, -1))
    assert ".inp_data(i_tx_data)" in rx and ".out_data(im_data)" in rx
    assert ".head_data(h_rx_data)" in rx and ".im_data(i_tx_data)" in rx
    ip = prior["instance"](parent, "ipv6_rx")
    for signal, wire in (("ll", "local_ll"), ("gua", "local_gua"), ("sn", "sn_low")):
        assert f".{signal}({wire})" in ip
        assert f".{signal}({signal})" in rx
    assert ".im_data(i6m_tx_data)" in ip
    assert ".meta_data(i6m_rx_data)" in prior["instance"](parent, "icmp6")
    code = []
    for module, name, width in ((rx, "h", 293), (parent, "i6m", 282)):
        pattern = rf"^  wire \[{width - 1}:0\] {name}_compact_tx_data.*?(?=^  assign {name}_rx_data = )"
        code.append(only(pattern, module))
        assert f"#(.W({width})) {name}_chan(" in module
        for port in ("tx", "rx"):
            assert f".{port}_data({name}_compact_{port}_data)" in module
        assign = f"assign {name}_rx_data = {name}_unpack({name}_compact_rx_data, {name}_rx_valid);"
        assert assign in module
    props = monitor("codecs").replace("// @PACK@", "\n".join(code))
    yield "codecs", unit, raw, props.replace("@LINK@", ll).replace("@GLOBAL@", gua)


def models(text):
    yield from link_models(text)
    for task, suffix in (("cache", "nbr"), ("na", "icmp6")):
        unit = "arty_top_core_" + suffix
        raw = extract(text, unit).split("endmodule")[0]
        prop = monitor(task)
        if task == "cache":
            banks = "".join(monitor("bank").replace("INDEX", str(i)) for i in range(4))
            prop = prop.replace("// @BANKS@", banks)
        else:
            timer = "wait_sfd" if "input nd_sfd," in raw else "wait"
            slot = "    // @WAIT@\n"
            assert prop.count(slot) == 1
            prop = prop.replace(slot, monitor(timer).split("\n", 1)[1])
        yield task, unit, raw, prop


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("Use a new private directory below out/ and enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for profile, text in (("compact", a), ("sfd", b)):
        print(profile, hashlib.sha256(text.encode()).hexdigest(), flush=True)
    jobs = list(models(a))
    if jobs != list(models(b)):
        raise ValueError("generated profiles differ")
    for task, unit, raw, prop in jobs:
        print(task, hashlib.sha256((raw + prop).encode()).hexdigest(), flush=True)
        run(work / task, raw + prop, unit, depth=3, count=prop.count("assert ("))
        count = prop.count("cover (")
        model = raw + prop
        guided = task == "na"
        guide = monitor("guide") if guided else ""
        if guided and "input nd_sfd," in raw:
            # Exercise early learning before the return in the guided traces.
            pin = ".resolve_data(PEER)"
            assert guide.count(pin) == 1
            guide = guide.replace(pin, ".nd_sfd(1'b0), " + pin)
        run(
            work / (task + "_cover"),
            model + guide,
            "f_na_guide" if guided else unit,
            depth=31 if guided else 8,
            task="cover",
            count=count,
        )
        if task == "na":
            old = "assign learn_data = {{{target, mac}, (~na_s)}, na_router};"
            assert model.count(old) == 1
            inverted = model.replace(old, old.replace("(~na_s)", "na_s"))
            run(
                work / "inverted",
                inverted + guide,
                "f_na_guide",
                depth=31,
                task="bmc",
                failure="assert (learn_data == {resolving,mac,!na_s,na_router});",
            )
        if task == "codecs":
            for name, old, new, marker in [
                (
                    "drop_all",
                    "? 3'd4 : 3'd0",
                    "? 3'd0 : 3'd0",
                    "assert (f_prefix[161:34] == dst);",
                ),
                (
                    "merge_groups",
                    "i6m_tx_data[181]",
                    "1'b1",
                    "assert (f_meta == i6m_tx_data);",
                ),
            ]:
                assert model.count(old) == 1
                run(
                    work / name,
                    model.replace(old, new),
                    unit,
                    depth=2,
                    task="bmc",
                    failure=marker,
                )
        if task == "cache":
            old = "age0 <= 8'b01111010;"
            assert model.count(old) == 1
            run(
                work / "late",
                model.replace(old, "age0 <= 8'b01111001;"),
                unit,
                depth=5,
                task="bmc",
                failure="assert (age0 == $past(f_expected0));",
            )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
