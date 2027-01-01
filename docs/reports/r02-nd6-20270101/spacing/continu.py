#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the nominal ND6 tail budget against the two generated tops."""

import argparse
import hashlib
import itertools
import re
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]
# From s01-space-20270101. Recompute the module digests with --space.
EGRESS = (
    "0b0f7f22b7128430953d7b04d659deecfe93c90696cef14cbe90403a963d05d4",
    "884f2ade06036f567bf90e1a293957becad45a7dfd50560d1ce9a5409b3c3d72",
)
BLOCKS = [
    "txhdl_chan",
    "txhdl_chan_event",
    "core_word_tx_cross",
    "core_tx_path",
    "core_tx_path_store",
    "core_tx_path_unpack",
    "mii_tx",
    "core_stamp_tx_cross",
    "core_stamp_input",
]


def read(path, expected):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected, path
    return {
        name: body
        for body, name in re.findall(
            r"^(module (\w+).*?^endmodule)\b", data.decode(), re.MULTILINE | re.DOTALL
        )
    }


def digest(modules):
    return hashlib.sha256(
        "\n".join(modules["arty_top_" + name] for name in BLOCKS).encode()
    ).hexdigest()


def instance(text, kind, name):
    (block,) = re.findall(
        r"^  " + re.escape(kind + " " + name) + r"\(.*?^  \);",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return block


def signals(block, port, bus):
    for suffix in ("data", "valid", "ready"):
        assert block.count(f".{port}_{suffix}({bus}_{suffix})") == 1, (
            port,
            bus,
            suffix,
        )


def channel(
    modules,
    parent,
    bus,
    sender,
    dest,
    clock="clk",
    width=38,
    kind="arty_top_txhdl_chan",
):
    block = modules[parent]
    queue = instance(block, f"{kind} #(.W({width}))", bus + "_chan")
    assert f".clk({clock}), .rst({clock.replace('clk', 'rst')})" in queue
    for end, (unit, port) in zip(("tx", "rx"), (sender, dest), strict=True):
        name = f"{bus}_{end}"
        signals(queue, end, name)
        signals(instance(block, parent + "_" + unit, unit), port, name)
        assert f"wire [{width - 1}:0] {name}_data;" in block


def verify(modules):
    chan = modules["arty_top_txhdl_chan"]
    for field in ("head", "tail"):
        assert f"reg [W-1:0] {field} = 0;" in chan
    assert "assign tx_ready = ~tail_v;" in chan
    core = "arty_top_core"
    producer = modules[core + "_icmp6"]
    assert "assign ns_end = (send_end & solicitation);" in producer
    assert "assign send_end = (send & (output_word == 3'h7));" in producer
    assert "assign due = (waiting & (timeout == 32'h3ffffff));" in producer
    assert "generating ? 16'b0000000000100000" in producer
    for bus, sender, receiver in (
        ("ie6p", ("icmp6", "out"), ("unreachable6", "control_data")),
        ("ic6p", ("unreachable6", "icmp_data"), ("arb6", "p0")),
        ("a6p", ("arb6", "payload"), ("ipv6_tx", "payload")),
        ("p2", ("ipv6_tx", "out"), ("tx_arb", "p2")),
        ("ep", ("tx_arb", "payload"), ("eth_tx", "pay")),
        ("ef", ("eth_tx", "out"), ("word_tx_cross", "inp")),
    ):
        channel(modules, core, bus, sender, receiver, "clk_net")
    eth = core + "_eth_tx"
    channel(modules, eth, "p", ("prefix", "out"), ("bound", "inp"), "clk_net")
    channel(modules, eth, "b", ("bound", "out"), ("fcs", "inp"), "clk_net")
    signals(instance(modules[eth], eth + "_prefix", "prefix"), "pay", "pay")
    signals(instance(modules[eth], eth + "_fcs", "fcs"), "out", "out")
    channel(
        modules, core, "fast_words", ("word_tx_cross", "out"), ("tx_path", "frames")
    )
    path = instance(modules[core], core + "_tx_path", "tx_path")
    signals(path, "out", "tx_frames")
    channel(
        modules,
        "arty_top",
        "txf",
        ("core", "tx_frames"),
        ("mii_tx", "frames"),
        "clk_tx",
        10,
    )
    for bus, sender, receiver, clock in (
        ("st", ("tx_path", "stamps"), ("stamp_tx_cross", "inp"), "clk"),
        ("net_st", ("stamp_tx_cross", "out"), ("stamp_input", "input"), "clk_net"),
    ):
        channel(
            modules,
            core,
            bus,
            sender,
            receiver,
            clock,
            140,
            "arty_top_txhdl_chan_event",
        )
    assert "reg [37:0] mem [0:15];" in modules[core + "_word_tx_cross"]
    store = modules[core + "_tx_path_store"]
    assert "reg [34:0] mem [0:1023];" in store and "reg [75:0] cookies [0:63];" in store


def rank(q, tail, crc):
    # Number of remaining unit transfers, including receipt of the last
    # partial word by FCS and its two output-only transitions.
    return sum((7 - i) * n for i, n in enumerate(q)) + 3 * tail + crc


def steps(q, tail, crc, ready):
    # One abstract NET edge. Only count words of the NS through its end.
    # A full register pair cannot refill on the same edge as its pop.
    next_q = list(q)
    for i, n in enumerate(q):
        if n and (q[i + 1] < 2 if i < 6 else ready):
            next_q[i] -= 1
            if i < 6:
                next_q[i + 1] += 1
    if tail and not any(q[:5]) and q[5] < 2:
        next_q[5] += 1
        tail = 0
    elif not tail and not any(q) and ready:
        crc -= 1
    return rank(next_q, tail, crc)


def bound():
    states = maximum = 0
    for q in itertools.product(range(3), repeat=7):
        for tail in (0, 1):
            if not tail and any(q[:5]):
                continue
            for crc in (2,) if tail or any(q) else (1, 2):
                before = rank(q, tail, crc)
                assert 0 <= steps(q, tail, crc, True) < before
                assert 0 < steps(q, tail, crc, False) <= before
                maximum = max(maximum, before)
                states += 1
    assert (states, maximum) == (2197, 61)

    # Reuse the conditional store budget and the 20-word bridge bound.
    store = runpy.run_path(str(REPORTS / "store-20261231/budget.py"))
    passage = runpy.run_path(str(REPORTS / "s01-passage-20270101/budget.py"))
    net = 20
    sys_ns, tx = store["SYS_NS"], store["TX_NS"]
    # Same single-credit calculation as s01-space-20270101/measure.py.
    launch = store["AFTER"] + store["FEEDBACK"]
    credit = store["PUBLISH_NS"] + (launch + 1) * tx + 3 * sys_ns
    ef = credit + launch * tx + sys_ns + 4 * sys_ns + 4 * net
    bridge, wire = passage["BRIDGE"], store["BOUND_NS"]
    assert (ef, bridge, wire) == (9110, 183800, 493550)
    total = maximum * (net + ef) + bridge + wire
    gap = (1 << 26) * net - total
    assert (total, gap) == (1234280, 1340943000)
    print("states", states, "max_rank", maximum, "ef_ns", ef)
    print("tail_ns", total, "retry_gap_ns", gap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tops", nargs=2, type=Path)
    parser.add_argument("--space", nargs=2, type=Path)
    args = parser.parse_args()
    evidence = (HERE.parent / "formal/results.txt").read_text().splitlines()
    if args.space:
        source = (REPORTS / "s01-space-20270101/results.txt").read_text()
        pins = re.findall(r"^rtl ([0-9a-f]{64})$", source, re.MULTILINE)
        assert (
            tuple(digest(read(p, sha)) for p, sha in zip(args.space, pins, strict=True))
            == EGRESS
        )
    for index, path in enumerate(args.tops):
        profile, sha = evidence[index].split()
        models = read(path, sha)
        verify(models)
        assert digest(models) == EGRESS[index]
        print(profile, digest(models))
    bound()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    main()
