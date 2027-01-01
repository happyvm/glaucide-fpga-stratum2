#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local checks on the generated Ethernet transmit chain."""

import re
import sys
from pathlib import Path

from affine import partition, prove_crc
from ports import check_ports

HERE = Path(__file__).resolve().parent
STORE = HERE.parent / "store-20261231"
MAC = HERE.parent / "p02-mac-20261231"
sys.path.insert(0, str(STORE))
sys.path.insert(0, str(MAC))
import drain
from store import once, run
from tail import tail
from verify import compare


def pins(top):
    text = drain.model(top)
    for name, file in [
        ("arty_top_txhdl_chan", MAC / "fifo.svh"),
        ("arty_top_core_tx_path_unpack", HERE / "bytes.svh"),
        ("arty_top_mii_tx", HERE / "pins.svh"),
    ]:
        (original,) = re.findall(
            r"^module " + name + r"\b.*?(?=^endmodule$)", text, re.MULTILINE | re.DOTALL
        )
        text = once(text, original, original + file.read_text())
    return text


FCS = "arty_top_core_eth_tx_fcs"


def packing(top):
    (rtl,) = re.findall(
        r"^module " + FCS + r"\(.*?(?=^endmodule$)",
        top.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    rtl, functions = partition(rtl)
    rtl = once(
        rtl,
        "input clk_net,",
        "input clk_net, input [31:0] crc_input, input [31:0] crc_zeros,",
    )
    monitor = (STORE / "fcs.svh").read_text()
    return rtl + (HERE / "packing.svh").read_text() + monitor, functions


STORE_UNIT = "arty_top_core_tx_path_store"


def cookies(top):
    (rtl,) = re.findall(
        r"^module " + STORE_UNIT + r"\(.*?(?=^endmodule$)",
        top.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    rtl = once(rtl, "input clk,", "input clk, input word_blocked, input ring_blocked,")
    rtl = once(
        rtl, "assign full = ((wptr ^ rb) == 11'h400);", "assign full = word_blocked;"
    )
    rtl = once(
        rtl,
        "assign cookie_full = ((cookie_wr ^ cookie_rd) == 7'h40);",
        "assign cookie_full = ring_blocked;",
    )
    return "`undef FORMAL\n" + rtl + (HERE / "cookie.svh").read_text()


def persistence(top):
    (rtl,) = re.findall(
        r"^module " + STORE_UNIT + r"\(.*?(?=^endmodule$)",
        top.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    (reject,) = re.findall(r"^  assign reject_w = .*?;", rtl, re.MULTILINE)
    for old, new in [
        (
            "input clk,",
            "input clk, input f_w, input f_r, input reject, input available, input terminal,",
        ),
        ("always @(posedge clk) begin", "always @(posedge clk) if (f_w) begin"),
        ("always @(posedge clk_tx) begin", "always @(posedge clk) if (f_r) begin"),
        ("(have & read_valid) & (busy | free)", "available & (busy | free)"),
        ("assign hlast = readq[0];", "assign hlast = terminal;"),
        (reject, "  assign reject_w = reject;"),
    ]:
        rtl = once(rtl, old, new)
    return "`undef FORMAL\n" + rtl + (HERE / "mute.svh").read_text()


def stimulus(text):
    text = re.sub(r"^ *cover .*?;\n", "", text, flags=re.MULTILINE)
    text = once(
        text, "    wire sfd,", "    wire [3:0] nibble; wire live;\n    wire sfd,"
    )
    text = once(text, ".sfd(sfd),", ".sfd(sfd),.txd(nibble),.tx_en(live),")
    prefix, end = text.rsplit("endmodule", 1)
    if end.strip():
        raise ValueError("unexpected drain suffix")
    return prefix + (HERE / "witness.svh").read_text()


def witnesses(work, pack, cookie, mute, output):
    for name, text, depth, count, unit, defines in [
        ("formats", pack, 23, 10, FCS, ""),
        ("tags", cookie, 37, 6, STORE_UNIT, "-DWITNESSES"),
        ("resolution", mute, 25, 2, STORE_UNIT, ""),
        ("last", stimulus(output), 218, 3, "drain", "-DETHERNET"),
    ]:
        run(work / name, text, "cover", depth, unit=unit, covers=count, defines=defines)
        print(
            name,
            "steps",
            *re.findall(r"step (\d+)", (work / name / "test/PASS").read_text()),
        )


def mutations(work, pack, cookie, mute, output):
    # Reach a one-octet final lane quickly in the negative runs only.
    long_frame = once(
        pack,
        "endmodule",
        """
always @(posedge clk_net) begin
    assume (!rst_net && out_ready && inp_valid);
    assume (inp_data[5:0] == (length == 60 ? 6'h22 : 6'h3c));
end
endmodule""",
    )
    output = stimulus(output)
    for name, text, depth, unit, old, new in [
        ("order", long_frame, 21, FCS, "sl0[7:0]", "sl0[15:8]"),
        (
            "padding",
            pack,
            6,
            FCS,
            "assign crc_word_data_1 = (pad ? masked",
            "assign crc_word_data_1 = (pad ? ~masked",
        ),
        ("tail", long_frame, 22, FCS, "(f << 32'h18)", "(f << 32'h10)"),
        ("token", cookie, 26, STORE_UNIT, "cookie_hi <= lo;", "cookie_hi <= hi;"),
        (
            "index",
            cookie,
            28,
            STORE_UNIT,
            "assign key_slot = (hi[9:0] - 10'h1);",
            "assign key_slot = hi[9:0];",
        ),
        (
            "unstable",
            mute,
            14,
            STORE_UNIT,
            "if (retire) begin",
            "if (retire || mute) begin",
        ),
        (
            "shift",
            output,
            18,
            "drain",
            "data <= (data << 32'h8);",
            "data <= (data << 32'h4);",
        ),
        (
            "nibble",
            output,
            46,
            "drain",
            "o_txd <= byte_rw[7:4];",
            "o_txd <= byte_rw[3:0];",
        ),
        ("restart", output, 45, "drain", "o_txd <= 13;", "o_txd <= 5;"),
    ]:
        run(
            work / name,
            once(text, old, new),
            "bmc",
            depth,
            True,
            unit=unit,
            defines="-DETHERNET"
            if unit == "drain"
            else "-DWITNESSES"
            if name in ("token", "index")
            else "",
        )


def main(top, sfd, work):
    if not __debug__:
        raise RuntimeError("Run without -O")
    compare(top, sfd)
    for profile in (top, sfd):
        check_ports(profile)
    print("both profiles: 12 sets of connections PASS")
    pack, functions = packing(top)
    prove_crc(work, functions)
    cookie = cookies(top)
    mute = persistence(top)
    output = pins(top)
    for name, model, depth, unit, defines, count in [
        ("pack", pack, 3, FCS, "", 40),
        ("cookie", cookie, 2, STORE_UNIT, "", 17),
        ("persistence", mute, 2, STORE_UNIT, "", 7),
        ("pins", output, 5, "drain", "-DETHERNET", 56),
    ]:
        dest = work / name
        run(dest, model, depth=depth, unit=unit, defines=defines)
        smt = (dest / "test/model/design_smt2.smt2").read_text()
        if (
            len(re.findall(r"^; yosys-smt2-assert ", smt, re.MULTILINE)) != count
            or "successful proof by k-induction" not in (dest / "test/PASS").read_text()
        ):
            raise ValueError(name)
        print(name, count, "assertions")
    witnesses(work, pack, cookie, mute, output)
    mutations(work, pack, cookie, mute, output)
    tail(top, work / "link")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
