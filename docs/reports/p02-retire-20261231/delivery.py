#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the generated SYS to NET stamp path with repeated common resets."""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
from store import once


def circuit(top):
    source = top.read_text()

    def extract(pattern):
        (match,) = re.findall(pattern, source, re.MULTILINE | re.DOTALL)
        return match

    def module(name):
        return extract(r"^module arty_top_" + name + r"\b.*?^endmodule")

    def connection(name):
        return extract(r"^  arty_top_" + name + r"\(.*?^  \);")

    for instance, pins in [
        ("core_tx_path_store store", ["stamps_data", "stamps_valid", "stamps_ready"]),
        (
            "core_tx_path tx_path",
            [
                "stamps_data(st_tx_data)",
                "stamps_valid(st_tx_valid)",
                "stamps_ready(st_tx_ready)",
            ],
        ),
        ("core_client client", ["tx_stamp(tx_stamp)", "stamp_present(client_present)"]),
        ("core_server server", ["tx_stamp(tx_stamp)", "stamp_tag(stamp_present)"]),
    ]:
        body = connection(instance)
        for pin in pins:
            if "(" not in pin:
                pin = f"{pin}({pin})"
            if body.count("." + pin) != 1:
                raise ValueError((instance, pin))

    chan = once(module("txhdl_chan_event"), "input clk,", "input clk, input enable,")
    chan = once(
        chan, "always @(posedge clk) begin", "always @(posedge clk) if (enable) begin"
    )
    cross = once(
        module("core_stamp_tx_cross"),
        "input clk,",
        "input clk, input sys, input net, output [5:0] observed,",
    )
    cross = once(
        cross, "always @(posedge clk) begin", "always @(posedge clk) if (sys) begin"
    )
    cross = once(
        cross,
        "always @(posedge clk_net) begin",
        "always @(posedge clk_net) if (net) begin",
    )
    cross = once(
        cross,
        "endmodule",
        "assign observed = {request^req1, req1^req2, req2^ack, ack^ack1, ack1^ack2, pending};\nendmodule",
    )
    inst = []
    for name, enable in [("st_chan", "sys"), ("net_st_chan", "net")]:
        body = connection(r"txhdl_chan_event #\(\.W\(140\)\) " + name)
        inst.append(once(body, "\n    .clk(", f"\n    .enable({enable}), .clk("))
    inst.append(
        once(
            connection("core_stamp_tx_cross stamp_tx_cross"),
            ".clk(clk),",
            ".clk(clk), .sys(sys), .net(net), .observed(observed),",
        )
    )
    inst.append(connection("core_stamp_input stamp_input"))
    monitor = once(
        (HERE / "delivery.sv").read_text(), "// INSERT_INSTANCES", "\n".join(inst)
    )
    return "\n".join(
        ["`undef FORMAL", chan, cross, module("core_stamp_input"), monitor]
    )


def check(work, text, mode, depth):
    work.mkdir(parents=True)
    (work / "delivery.sv").write_text(text)
    (work / "run.sby").write_text(f"""[options]
mode {mode}
depth {depth}
timeout 120
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire delivery.sv
prep -top delivery -flatten
check -assert
[files]
delivery.sv
""")
    with (work / "log").open("w") as log:
        proc = subprocess.run(
            ["sby", "run.sby"],
            check=False,
            cwd=work,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    expected = mode == "bmc"
    if proc.returncode != (2 if expected else 0):
        raise ValueError((work / "log").read_text()[-800:])
    result = (work / "run" / ("FAIL" if expected else "PASS")).read_text()
    marker, count = {
        "bmc": ("failed assertion", 1),
        "prove": ("successful proof by k-induction", 1),
        "cover": ("reached cover statement", 3),
    }[mode]
    if result.count(marker) < count:
        raise ValueError(result)
    if mode == "prove":
        smt = (work / "run/model/design_smt2.smt2").read_text()
        if len(re.findall(r"^; yosys-smt2-assert ", smt, re.MULTILINE)) != 15:
            raise ValueError("unexpected assertion count")
        print("15 assertions")
    if mode == "cover":
        for line in result.splitlines():
            if marker in line:
                print("cover", line.split("step ")[-1])
    print(work.name, "rejected" if expected else "PASS", flush=True)


def main(compact, sfd, work):
    text = circuit(sfd)
    if circuit(compact) != text:
        raise ValueError("NET modules differ")
    check(work / "delivery", text, "prove", 2)
    check(work / "witness", text, "cover", 18)
    for name, old, new in [
        (
            "role",
            "assign client = (input_valid & input_data[139]);",
            "assign client = (input_valid & ~input_data[139]);",
        ),
        ("tag", "input_data[138:128]", "(input_data[138:128] ^ 11'd1)"),
        ("flush", "if (rst || (head_v && rx_ready))", "if (head_v && rx_ready)"),
    ]:
        check(work / name, once(text, old, new), "bmc", 12)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
