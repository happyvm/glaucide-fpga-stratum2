#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all four IPv6 NUD controllers on generated 50 MHz split clock RTL."""

import hashlib
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[2] / "p02-top-20261231/check.py"))
UNIT = "arty_top_core_nbr"


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def cache(path):
    top = path.read_text()
    core = BASE["extract"](top, "arty_top_core")
    block = BASE["instance"](core, "nbr")
    for port, net, bits in [
        ("learn", "ndl_rx", 182),
        ("lookup", "ndlk_rx", 128),
        ("rsp", "ndr_tx", 50),
    ]:
        for field in ("data", "valid", "ready"):
            assert f".{port}_{field}({net}_{field})" in block
        assert f"wire [{bits - 1}:0] {net}_data;" in core
    tie = BASE["only"](r"\.flush\((\w+)\)", block)
    assert f"assign {tie} = 1'b0;" in core
    instances = {
        unit: BASE["instance"](core, unit)
        for unit in ["client", "icmp6", "nud_feedback", "nud_events", "nbr"]
    }
    for name in ("clk_net", "rst_net"):
        assert all(f".{name}({name})" in inst for inst in instances.values())

    def connection(net, width, ports):
        size = f"[{width - 1}:0] " if width > 1 else ""
        assert f"wire {size}{net};" in core
        for key, port in ports:
            assert f".{port}({net})" in instances[key]

    for name, width in [("nud_ip", 128), ("nud_mac", 48), ("nud_valid", 1)]:
        connection(name, width, [("nbr", name), ("icmp6", name)])
    connection("nd_used", 1, [("client", "nd_used"), ("nud_feedback", "used")])
    connection("nud_status", 3, [("icmp6", "nud_status"), ("nud_feedback", "status")])
    connection("used", 1, [("nud_events", "used"), ("nbr", "nd_used")])
    connection("status", 3, [("nud_events", "status"), ("nbr", "nud_status")])
    for field in ("data", "ready", "valid"):
        assert f".req6_{field}(cq6_tx_{field})" in instances["client"]

    def module(name):
        return BASE["extract"](top, "arty_top_core_" + name)

    feedback = "".join(module(name) for name in ["nud_feedback", "nud_events"])
    feedback += BASE["only"](r"^module arty_top_txhdl_chan #.*?^endmodule$", top) + "\n"
    channel = BASE["only"](
        r"^  arty_top_txhdl_chan #\(\.W\(4\)\) nud_event_chan\(.*?^  \);", core
    )
    assert ".clk(clk_net), .rst(rst_net)" in channel
    decls = []
    for side, unit in [("tx", "nud_feedback"), ("rx", "nud_events")]:
        for suffix in ["data", "valid", "ready"]:
            port = f"{side}_{suffix}"
            net = f"nud_event_{port}"
            assert f".{port}({net})" in channel
            assert f"({net})" in instances[unit]
            decls.append(BASE["only"](rf"^  wire (?:\[3:0\] )?{net};$", core))
    joined = "\n".join(
        [*decls, instances["nud_feedback"], channel, instances["nud_events"]]
    )
    feedback += once(read("feedback"), "// @PATH@", joined)
    client = module("client").removesuffix("endmodule\n")
    client += "  always @(posedge clk_net) assert (nd_used == (req6_valid && req6_ready));\nendmodule\n"
    return module("nbr"), feedback, client


def read(name):
    return (HERE / (name + ".svh")).read_text()


def model(raw, witness=None):
    banks = "".join(read("bank").replace("INDEX", str(i)) for i in range(4))
    monitor = once(read("cache"), "// @BANKS@", banks)
    monitor = once(monitor, "// @COVER@", read(witness) if witness else "")
    return raw.removesuffix("endmodule\n") + monitor, monitor


def accelerated(raw):
    for initial, replacement in [(249_999_999, 3), (67_108_863, 2)]:
        old = f"29'b{initial:029b}"
        assert raw.count(old) == 4, old
        raw = raw.replace(old, f"29'd{replacement}")
    return raw


def wrapper(raw, name):
    if name == "flow":
        raw = accelerated(raw)
        monitor = """
always @(posedge clk_net) begin
  cover (nud_pending[0] && nud_count0 == 0 && !nud_status[1]);
  cover (nud_count0 == 3 && nud_timer0 == 0 && !nud_status[2] && nud_active[0]);
  cover (nud_count0 == 3 && nud_timer0 == 0 && learn_valid && nud_status[2]);
end
"""
    elif name == "rotation":
        raw = accelerated(raw)
        monitor = """
always @(posedge clk_net) begin
  cover (nud_active == 15 && due == 15 && nud_valid);
  cover (nud_active == 0 && age0 == 128 && age1 == 128 && age2 == 128 && age3 == 128);
end
"""
    elif name == "aging":
        raw = once(raw, "age_div == 27'h2faf07f", "age_div == 27'd0")
        monitor = """
always @(posedge clk_net) begin
  cover (age0 == 29 && v0 && !stale0);
  cover (age0 == 30 && v0 && stale0);
end
"""
    else:
        raise ValueError(name)
    monitor += "endmodule\n" + read(name)
    return raw.removesuffix("endmodule\n") + monitor, monitor


def controls(work, raw, feedback):
    def fail(name, unit, text, depth, marker):
        BASE["run"](work / name, text, unit, depth=depth, task="bmc", failure=marker)

    fail(
        "return",
        "feedback",
        once(feedback, "{used, status};", "{used, status[2], status[0], status[1]};"),
        3,
        "assert (nud_event_rx_valid && {used,status} == $past({nd_used,nud_status}));",
    )
    for name, old, new, marker in [
        (
            "read",
            "nd_used & nud_selected[0]",
            "lk_take & k0",
            "assert (nud_active[0] == $past((nud_active[0] || f_use0) && !f_cancel0 && !f_drop0));",
        ),
        (
            "delay",
            f"nud_timer0 <= 29'b{249_999_999:029b};",
            "nud_timer0 <= 29'd249999998;",
            "assert (nud_timer0 == $past(f_timer0));",
        ),
    ]:
        fail(name, UNIT, model(once(raw, old, new))[0], 5, marker)

    # In these directed controls only, use the same reduced delays in
    # the implementation and monitor. Keep the indication under test.
    reduced = model(accelerated(raw))[0]
    reduced = once(reduced, "29'd249999999", "29'd3")
    reduced = once(reduced, "29'd67108863", "29'd2")
    fail(
        "cursor",
        "rotation",
        once(reduced, "nud_rr <= (slot + 2'h1);", "nud_rr <= slot;") + read("rotation"),
        21,
        "assert (nud_rr == ($past(rst_net || flush) ? 2'b0 : $past(f_take ? f_after : nud_rr)));",
    )
    for name, old, new, marker, depth in [
        (
            "target",
            "assign nud_ip = (pick[0] ? ip0",
            "assign nud_ip = (pick[0] ? ip1",
            "assert ({nud_ip,nud_mac} == {ip0,mac0});",
            11,
        ),
        (
            "premature",
            "if (fired[0])",
            "if (nud_pending[0])",
            "assert (nud_count0 == $past(f_count0));",
            14,
        ),
        (
            "cancel",
            "nud_pending <= ((sent ? 4'b0000 : (nud_pending | accepted)) & (~stop));",
            "nud_pending <= sent ? 4'b0000 : (nud_pending | accepted);",
            "assert (nud_pending[0] == $past(f_pending0 && !f_cancel0));",
            14,
        ),
        (
            "interval",
            "nud_timer0 <= 29'd2;",
            "nud_timer0 <= 29'd1;",
            "assert (nud_timer0 == $past(f_timer0));",
            16,
        ),
        (
            "budget",
            "assign expire0 = ((((nud_active[0] & (nud_count0 == 2'h3))",
            "assign expire0 = ((((nud_active[0] & (nud_count0 == 2'h2))",
            "assert (nud_valid == f_offer);",
            26,
        ),
        (
            "deadline",
            " & idle) & (~(learn_valid & lh0))",
            " & 1'b1) & (~(learn_valid & lh0))",
            "assert (age0 == $past(f_age0));",
            33,
        ),
    ]:
        fail(name, "flow", once(reduced, old, new) + read("flow"), depth, marker)


def main(compact, sfd, plain, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    modules = cache(compact)
    assert cache(plain) == modules, "different plain modules"
    raw_sfd, feedback_sfd, client_sfd = cache(sfd)
    assert (raw_sfd, feedback_sfd) == modules[:2], "different cache or feedback"
    raw, feedback, client = modules
    print("cache RTL", hashlib.sha256(raw.encode()).hexdigest(), flush=True)
    for name, top, text, count in [
        ("client", "arty_top_core_client", client, 1),
        ("client_sfd", "arty_top_core_client", client_sfd, 1),
        ("feedback", "feedback", feedback, read("feedback").count("assert (")),
        ("cache", UNIT, model(raw)[0], model(raw)[1].count("assert (")),
    ]:
        print(name, hashlib.sha256(text.encode()).hexdigest(), flush=True)
        BASE["run"](work / name, text, top, depth=3, task="prove", count=count)
    for name, depth in [("cover", 8), ("flow", 35), ("rotation", 71), ("aging", 133)]:
        if name == "cover":
            text, monitor = model(raw, name)
            top = UNIT
        else:
            text, monitor = wrapper(raw, name)
            top = name
        print(name, hashlib.sha256(text.encode()).hexdigest(), flush=True)
        BASE["run"](
            work / ("direct" if name == "cover" else name),
            text,
            top,
            depth=depth,
            task="cover",
            count=monitor.count("cover ("),
        )

    controls(work, raw, feedback)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
