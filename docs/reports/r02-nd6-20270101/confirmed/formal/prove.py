#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""ICMPv6 resolution and synchronized departure monitor on split NET."""

import hashlib
import ipaddress
import os
import runpy
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parents[2] / "p02-top-20261231/check.py"))
run, only, extract = (prior[k] for k in ("run", "only", "extract"))
UNIT = "arty_top_core_icmp6"
REAL = 67108863
SHORT = 9  # eight NA words and CK0 precede CK1
ADDR = {"local_ll": 128, "local_gua": 128, "gua_valid": 1}


def monitor(name):
    return (HERE / (name + ".svh")).read_text()


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected exactly one instance of {old}")
    return text.replace(old, new)


def model(text):
    raw = extract(text, UNIT).removesuffix("endmodule\n")
    parent = extract(text, "arty_top_core")
    cfg = extract(text, "arty_top_core_cfg")
    for block in ("cfg", "icmp6"):
        body = prior["instance"](parent, block)
        for pin in [*ADDR, "clk_net", "rst_net"]:
            assert f".{pin}({pin})" in body
    bindings = []
    for pin, width in ADDR.items():
        literal = only(rf"assign {pin} = (128'b[01]{{128}}|[01]);", cfg)
        size = "" if width == 1 else "[127:0] "
        assert (len(literal) == 1) == (width == 1)
        raw = replace_once(raw, f"  input {size}{pin},\n", "")
        bindings.append(f"  wire {size}{pin} = {literal};")
    return replace_once(raw, "\n);", "\n);\n" + "\n".join(bindings))


def guide(count=7, group=False, hold=0, lag=2, early=False, local=False):
    # A complete NA with a checksum built independently of the RTL.
    src = ipaddress.IPv6Address("2001:db8::11").packed
    dst = ipaddress.IPv6Address("ff02::1" if group else "2001:db8:0:1::50:1").packed
    packet = struct.pack(
        "!BBHI16sBB6s", 136, 0, 0, 0x80000000 if group else 0x40000000,
        src, 2, 1, bytes.fromhex("020000000011")
    )
    data = src + dst + struct.pack("!II", len(packet), 58) + packet
    checksum = sum(word for word, in struct.iter_unpack("!H", data))
    while checksum > 65535:
        checksum = (checksum >> 16) + (checksum & 65535)
    packet = packet[:2] + struct.pack("!H", checksum ^ 65535) + packet[4:]
    return (monitor("guide").replace("@DATA@", packet.hex())
            .replace("@GROUP@", f"1'b{int(group)}")
            .replace("@HOLD@", str(hold))
            .replace("@LAG@", str(lag))
            .replace("@EARLY@", f"1'b{int(early)}")
            .replace("@PEER@", "OWN" if local else "PEER")
            .replace("@COUNT@", str(count)))


def build(raw, last, covers=()):
    if last != REAL:
        raw = replace_once(raw, "timeout == 32'h3ffffff", f"timeout == 32'h{last:x}")
    props = monitor("check").replace("@LAST@", str(last))
    items = "\n  ".join(f"cover ({c});" for c in covers)
    return raw + props.replace("// @COVERS@", items)


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for profile, text in (("compact", a), ("sfd", b)):
        print(profile, digest(text), flush=True)
    raw = model(a)
    if model(b) != raw:
        raise ValueError("ICMPv6 module or static address bindings differ")
    live = build(raw, REAL)
    print("monitor", digest(live), flush=True)
    run(work / "induction", live, UNIT, depth=3, count=monitor("check").count("assert ("))
    cases = [
        ("live", REAL, guide(1), 40, [
            "f_stall && $past(f_stall,2) && $past(f_stall)",
            "f_final && !waiting && f_tries == 0",
            "f_launch && f_tries == 0 && timeout == 0",
            "f_armed && f_tries == 1 && timeout == 0",
            "learn_valid && na_s && f_tries == 1 && !f_expire",
        ]),
        ("local", REAL, guide(local=True), 8, [
            "f_drop && f_tries == 0 && nd_result == 2",
        ]),
        ("early", REAL, guide(1, True, lag=19, early=True), 69, [
            "learn_valid && !na_s && f_pending && !f_launch && f_tries == 0",
            "resolve_valid && !f_active && f_pending && f_edge && !resolve_ready",
            "f_new && $past(f_edge && !f_active && f_pending)",
            "f_final && f_addr[7:0] == 8'h12 && f_tries == 0",
        ]),
        ("coincident", REAL, guide(1, True, lag=7, early=True), 35, [
            "learn_valid && f_launch && nd_result == 1",
            "f_new && !waiting && !in_flight && attempts == 0 && $past(f_launch && learn_valid)",
        ]),
        ("silent", SHORT, guide(), 104, [
            "f_retry && f_tries == 1",
            "f_retry && f_tries == 2",
            "f_final && f_tries == 2 && $past(f_stall,3)",
            "f_fail && nd_result == 2",
            "f_new && f_tries == 0 && $past(f_fail)",
        ]),
        ("held", SHORT, guide(1, False, 3), 40, [
            "f_expire && f_offer && !learn_ready && !retry && !exhausted",
            "f_expire && learn_valid && f_tries == 1 && $past(f_offer && !learn_ready,2)",
        ]),
        ("deadline", SHORT, guide(3, True), 104, [
            "learn_valid && !na_s && f_group && f_expire && f_tries == 3 && nd_result == 1",
            "f_valid && $past(learn_valid && f_expire) && attempts == 0 && !waiting",
        ]),
        ("paused", SHORT, guide(lag=19), 155, [
            "f_launch && f_tries == 0 && $past(f_pending,12) && timeout == 0",
            "f_launch && f_tries == 2 && $past(f_pending,12) && timeout == 0",
            "f_fail && $past(f_launch,10)",
        ]),
    ]
    for name, last, driver, depth, covers in cases:
        job = build(raw, last, covers) + driver
        print(name, digest(job), flush=True)
        run(work / name, job, "f_trial", depth=depth, task="cover", count=len(covers))

    # Mutations are confined to private extracted copies.
    for name, old, new, marker, last, driver, depth in [
        ("blocked", "send & (output_word == 3'h7)", "sending & (output_word == 3'h7)",
         "assert (f_final == (send_end && solicitation));", REAL, guide(), 20),
        ("before", "if ((armed & (~due)))", "if ((waiting & (~due)))",
         "assert (timeout == 0 && f_tries < 3);", REAL, guide(lag=19), 26),
        ("falling", "sfd2 ^ sfd_seen", "sfd2 & ~sfd_seen",
         "assert (sfd_edge == f_edge);", SHORT, guide(), 62),
        ("old", "((first & (~waiting)) & (~in_flight))", "(first & (~waiting))",
         "assert (resolve_ready == f_new);", REAL, guide(1, True, lag=19, early=True), 35),
        ("two", "due & (attempts == 2'h3)", "due & (attempts == 2'h2)",
         "assert (exhausted == f_fail);", SHORT, guide(), 70),
        ("race", "((due & (attempts == 2'h3)) & first)", "(due & (attempts == 2'h3))",
         "assert (nd_result == 1);", SHORT, guide(3, True), 104),
    ]:
        mutant = build(replace_once(raw, old, new), last) + driver
        run(work / name, mutant, "f_trial", task="bmc", depth=depth, failure=marker)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
