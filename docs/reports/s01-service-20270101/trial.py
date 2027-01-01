#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Five concurrent sources on the generated IPv4/IPv6 to MII path."""

import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "p02-mac-20261231"))
import bench
import packets
from packets import ABORT, POLL, UDP
from store import once

REPLY = UDP - POLL - ABORT
DEPTH = 370
PAUSE = 120000


def packet(i, targets=None):
    desc, body, wire, cookie = packets.packet(i, targets)
    if i not in (8, 9, 24, 25):
        return desc, body, wire, cookie
    # Maximum size IP datagrams. Only the IP and Ethernet layers are exercised.
    v6 = i >= 24
    size = 1460 if v6 else 1480
    body = bytes((17 * i + j) % 256 for j in range(size))
    desc = (
        desc[: -3 if v6 else -2] + struct.pack(">H", size) + (desc[-1:] if v6 else b"")
    )
    frame = bytearray(wire[8 : 8 + 14 + (40 if v6 else 20)])
    if v6:
        frame[18:20] = struct.pack(">H", size)
    else:
        frame[16:18] = struct.pack(">H", size + 20)
        frame[24:26] = b"\0\0"
        frame[24:26] = struct.pack(">H", packets.checksum(frame[14:]))
    frame += body
    return desc, body, wire[:8] + frame + struct.pack("<I", zlib.crc32(frame)), cookie


def vectors(work, targets):
    work.mkdir()
    with (
        (work / "headers.hex").open("w") as heads,
        (work / "words.hex").open("w") as words,
    ):
        for i in range(40):
            desc, body, _, _ = packet(i, targets)
            print(desc.hex().zfill(84), file=heads)
            for pos in range(0, 4 * DEPTH, 4):
                last = pos + 4 == len(body)
                item = int.from_bytes(body[pos : pos + 4], "big")
                beat = item << 6 | 60 | last << 1 | (last and i in ABORT)
                print(f"{beat:010x}", file=words)


def compile_tb(top, work):
    work.mkdir(parents=True)
    tb = bench.assemble(top)
    for old, new in [
        ("[0:799]", f"[0:{40 * DEPTH - 1}]"),
        ("20*id+index", f"{DEPTH}*id+index"),
        (
            "forever #20 clk_tx = !clk_tx;",
            "forever begin #20; if (running) clk_tx = !clk_tx; end",
        ),
        (
            "wire reserve = (net_count % 31)<6;",
            """
  wire reserve = net_count>=2300 && net_count<19035;
  initial begin
    wait(launch);
    @(negedge clk_tx);
    running=0;
    $display("P %0d",$time);
    #@PAUSE;
    if (!tx_path.store.full) $fatal(1,"store never filled");
    running<=1;
    $display("U %0d",$time);
  end
  initial begin #2000000; $fatal(1,"timeout"); end
  always @(posedge clk) if (!rst && tx_path.store.full) waiting<=waiting+1;
  """.replace("@PAUSE", str(PAUSE)),
        ),
        (
            "if (tx_path.store.pend && !st_tx_ready) waiting<=waiting+1;",
            'if (tx_path.store.pend && !st_tx_ready) $fatal(1,"stamp stall");',
        ),
        ("sys_count%23 == 1", "1'b1"),
        (
            "fast_time<=fast_time+96'd184467440737;",
            """fast_time<=fast_time+96'd184467440737;
    if (sys_count==jump) begin
      fast_time<=fast_time+96'd184467440737+(96'd1<<64);
      $display("J %0d",$time);
    end""",
        ),
        (
            "integer phase;",
            """reg running=1; integer phase, jump;
  initial if (!$value$plusargs("jump=%d",jump)) jump=-1;""",
        ),
        ("repeat(15000)", "repeat(26000)"),
        (
            "if (request[i] && grant[i])",
            """if (request[i] && !offered) $display("Q %0d %0d",$time,id);
        offered<=request[i];
        if (request[i] && grant[i])""",
        ),
        ("reg active=0;", "reg active=0, offered=0;"),
    ]:
        tb = once(tb, old, new)
    (work / "path.sv").write_text(tb)
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-s",
            "mac",
            "-o",
            work / "path",
            top,
            bench.wire.DEBUG,
            work / "path.sv",
        ],
        check=True,
    )


def simulate(work, case, phase, jump=-1):
    output = work / case / f"{phase}.log"
    with output.open("w") as log:
        subprocess.run(
            ["vvp", work / "path", f"+phase={phase}", f"+jump={jump}", "+classic"],
            stdout=log,
            stderr=subprocess.STDOUT,
            cwd=output.parent,
            check=True,
            timeout=120,
        )
    return output


JUMP = 32395


def prepare(work):
    vectors(work / "cal", {})
    rows = [s.split() for s in simulate(work, "cal", 0).read_text().splitlines()]
    order = [int(r[2]) for r in rows if r[0] == "E" and int(r[2]) not in ABORT]
    times = [int(r[2], 16) for r in rows if r[0] == "S"]
    targets = {i: t + 86 for i, t in zip(order, times, strict=True) if i in REPLY}
    before = {
        i
        for i, r in zip(order, [r for r in rows if r[0] == "C"], strict=True)
        if i in REPLY and int(r[1]) < 10 * JUMP + 425
    }
    if before != {32, 17}:
        raise ValueError(before)
    sets = {
        "pause": targets,
        "step": {i: t + ((i not in before) << 32) for i, t in targets.items()},
    }
    for name, values in sets.items():
        vectors(work / name, values)
    return sets


def main(top, work):
    compile_tb(top, work)
    prepare(work)

    def job(pair):
        case, phase = pair
        simulate(work, case, phase, JUMP if case == "step" else -1)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(job, [(k, i) for i in range(40) for k in ("pause", "step")]))


if __name__ == "__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
