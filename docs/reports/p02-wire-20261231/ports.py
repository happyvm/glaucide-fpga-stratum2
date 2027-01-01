# SPDX-License-Identifier: Apache-2.0
"""Verify the stitching between the separately checked modules."""

import re


def check_ports(top):
    source = top.read_text()

    def instance(name):
        scope = source
        if name.endswith(" w_chan"):
            (scope,) = re.findall(
                r"^module arty_top_core_tx_path\(.*?^endmodule",
                source,
                re.MULTILINE | re.DOTALL,
            )
        (body,) = re.findall(
            r"^  arty_top_" + name + r"\((.*?)^  \);", scope, re.MULTILINE | re.DOTALL
        )
        return dict(re.findall(r"\.(\w+)\((\w+)\)", body))

    def expect(name, **ports):
        pins = instance(name)
        for port, net in ports.items():
            if pins.get(port) != net:
                raise ValueError((name, port, net))

    def bus(prefix, net):
        return {
            prefix + "_" + kind: net + "_" + kind for kind in ("data", "valid", "ready")
        }

    for name, signal, clock, width in [
        ("ef", "ef", "net", 38),
        ("fast_words", "fast_words", "", 38),
        ("w", "w", "tx", 38),
        ("txf", "txf", "tx", 10),
    ]:
        suffix = "_" + clock if clock else ""
        expect(
            r"txhdl_chan #\(\.W\(" + str(width) + r"\)\) " + name + "_chan",
            clk="clk" + suffix,
            rst="rst" + suffix,
            **bus("tx", signal + "_tx"),
            **bus("rx", signal + "_rx"),
        )
    expect(
        "core_eth_tx_fcs fcs",
        clk_net="clk_net",
        rst_net="rst_net",
        **bus("out", "out"),
        **bus("inp", "b_rx"),
    )
    expect(
        "core_eth_tx eth_tx",
        clk_net="clk_net",
        rst_net="rst_net",
        **bus("out", "ef_tx"),
    )
    expect(
        "core_word_tx_cross word_tx_cross",
        clk_net="clk_net",
        rst_net="rst_net",
        clk="clk",
        rst="rst",
        **bus("inp", "ef_rx"),
        **bus("out", "fast_words_tx"),
    )
    clocks = {"clk_tx": "clk_tx", "rst_tx": "rst_tx"}
    expect(
        "core_tx_path tx_path",
        clk="clk",
        rst="rst",
        **clocks,
        **bus("frames", "fast_words_rx"),
        **bus("out", "tx_frames"),
        sfd="tx_sfd",
        mute="tx_mute",
        underrun="tx_underrun",
    )
    expect(
        "core_tx_path_store store",
        clk="clk",
        rst="rst",
        **clocks,
        **bus("frames", "frames"),
        **bus("tx_frames", "w_tx"),
        sfd="sfd",
        mute="mute",
        underrun="underrun",
    )
    expect(
        "core_tx_path_unpack unpack",
        **clocks,
        **bus("inp", "w_rx"),
        **bus("out", "out"),
    )
    expect(
        "core core",
        **clocks,
        clk="clk",
        rst="rst",
        clk_net="clk_net",
        rst_net="rst_net",
        **bus("tx_frames", "txf_tx"),
        tx_sfd="tsfd",
        tx_mute="mute",
        tx_underrun="und",
    )
    expect(
        "mii_tx mii_tx",
        **clocks,
        **bus("frames", "txf_rx"),
        sfd="tsfd",
        mute="mute",
        underrun="und",
        txd="txd",
        tx_en="tx_en",
    )
