#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exact 32.32 expiry on the split MII top. No writes to the server or its history.

The normal run advances the 32.64 clock before each input burst at a fixed
phase, also dating the synthetic source's last sample and correction one
second earlier. A stale-source control omits those two refreshes. The
original RX and TX timestamp pipelines, their biases and both cache ways
operate without overrides. Only the time *between* polls is compressed.
"""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
import replay
from score import verify

SECOND = 1 << 32
LIMIT = 2048 * SECOND
MASK = (1 << 64) - 1
BENCH = r"""
    repeat (1230) @(negedge rx);
    for (integer k = 1; k <= count; k = k + 1) begin
      $display("NEXT %0d", k);
      $fflush();
      if ($fscanf(32'h80000000, "%d %h", n, elapsed_q32) != 2 || n != k)
        $fatal(1, "invalid age stimulus");
      @(negedge clk);
      if (k == 1) begin
        base = dut.core.clock.acc;
        if ($test$plusargs("era")) base[95:64] = 32'hffffff80;
      end
      dut.core.clock.acc = base + {elapsed_q32, 32'd0};
      if (k == 1 || !$test$plusargs("stale")) begin
        dut.core.sync.engine.state.t4 = dut.core.clock.acc[95:32] - 64'h100000000;
        dut.core.sync.engine.servo.update_time = dut.core.clock.acc[95:32] - 64'h100000000;
      end
      // Let the status propagate and any gateway resolution burst drain.
      repeat (600) @(negedge rx);
      $display("INPUT %0d", k);
      feed("batch.hex");
      repeat (870) @(negedge rx);
    end
    $finish;
  end
  initial if (!$value$plusargs("count=%d", count)) $fatal(1, "missing count");
  initial #1000000 $fatal(1, "age timeout");
  `define SAGE dut.core.server
  always @(posedge net) if (!rst && `SAGE.done)
    $display("AGE %0d %h %h %h %h %h", $time, `SAGE.age, `SAGE.events,
        {`SAGE.main_hit,`SAGE.old_hit}, {`SAGE.fresh,`SAGE.expired},
        {`SAGE.clock_ok,`SAGE.cache_ok});
  always @(posedge clk) if (!rst && dut.core.rx_path.egress.is_sfd)
    $display("RX_CLOCK %0d %h", $time, dut.core.epoch_snapshot[95:32]);
endmodule
"""


def build(folder, top):
    source = replay.TB.read_text()
    source = source.replace("integer fd, n;", "integer fd, n, count; reg [95:0] base; reg [63:0] elapsed_q32;")
    source = source[:source.index('    feed("mii.hex");')] + BENCH
    (folder / "age_tb.sv").write_text(source)
    # Keep the absolute T2 oracle. The 600-cycle wait before the first
    # probe already carries this fixture past the end of the UTC guard.
    subprocess.run(["iverilog", "-g2012", *replay.servo_startup_flags(top), "-DCHECK_METADATA", "-s", "arty_channels_tb",
                    "-s", "observe", "-s", "x02_watch", "-o", "sim", top,
                    "age_tb.sv", replay.LEAP, HERE / "watch.sv"], cwd=folder, check=True)


def decode(batch, ip, request, armed, hit, history):
    # Reuse the X02 wire decoder for synchronized traffic. The stale
    # fixture explicitly expects LI=3/stratum=16 instead of LI=0/stratum=2.
    if armed:
        return replay.decode(batch, ip, request, hit, history)
    src, dst, port, key, nonce, *_ = request
    trace = [(int(line.split()[1]), int(line.split()[2], 16))
             for line in batch if line.startswith("TX ")]
    (family, packet), = list(replay.unicast(trace))
    assert family == ip and (packet.src, packet.dst) == (dst, src)
    pkt = replay.udp.UdpDatagram.parse(dst, src, packet.payload)
    assert (pkt.sport, pkt.dport) == (123, port) and packet.payload[6:8] != bytes(2)
    reply = replay.ntp.NtpPacket.parse(pkt.payload)
    assert (reply.mode, reply.vn, reply.li, reply.stratum) == (4, 4, 3, 16)
    assert reply.extensions == replay.signature(pkt.payload[:48], key)
    assert reply.orig_ts == nonce and 0 < (reply.xmit_ts - reply.recv_ts) & MASK < (1 << 27)
    stamp, = [int(line.split()[-1], 16) for line in batch if line.startswith("X02 CAP ")]
    return reply.recv_ts, stamp


def trial(folder, ip, signed, old, delta, stale, era):
    age = LIMIT + delta
    # (offset from the first SFD, index of earlier reply to request, expected hit)
    plan = [(0, 0, False)]
    if old:
        plan.append((SECOND, 0, False))
    target = len(plan)
    plan.append((age, 1, delta < 0 and not stale))
    if not stale:
        # The younger entry survives promotion. In a main-way test, the
        # new exchange must also be usable after a classic fallback.
        plan.append((age + SECOND // 2, 2, True))
    name = f"age-{ip}-{int(signed)}-{int(old)}-{delta}-{int(stale)}-{int(era)}"
    cmd = ["timeout", "90s", "vvp", "sim", "+li=0", f"+count={len(plan)}"]
    if stale:
        cmd.append("+stale")
    if era:
        cmd.append("+era")
    lines, cookies, stamps = [], [0], [0]

    def response():
        i = len(cookies) - 1
        elapsed, ref, hit = plan[i]
        batch = lines[lines.index(f"INPUT {i + 1}") + 1:]
        t2, stamp = decode(batch, ip, request, not stale or i == 0, hit, stamps[ref])
        raw, = [int(line.split()[-1], 16) for line in batch if line.startswith("RX_CLOCK ")]
        assert t2 == (raw - 494) & MASK, ("RX bias", t2, raw)
        if i:
            assert (t2 - cookies[1]) & MASK == elapsed, ("age on wire", i, t2, cookies[1])
        cookies.append(t2)
        stamps.append(stamp)

    with subprocess.Popen(cmd, cwd=folder, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            for raw in proc.stdout:
                line = raw.rstrip()
                lines.append(line)
                if line.startswith(("FATAL:", "ERROR:")):
                    raise RuntimeError(line)
                if not line.startswith("NEXT "):
                    continue
                n = int(line.split()[1])
                if n > 1:
                    response()
                assert n == len(cookies)
                elapsed, ref, _ = plan[n - 1]
                request = replay.stimulus(folder, ip, signed, "chain", n, cookies[ref])
                print(n, f"{elapsed:016x}", file=proc.stdin, flush=True)
            assert proc.wait() == 0
            response()
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.stdout.read()
            (folder / f"{name}.log").write_text("\n".join(lines) + "\n")

    assert len(cookies) == len(plan) + 1
    assert (cookies[target + 1] < cookies[1]) == era
    result = verify(lines)
    assert result["server"] == len(plan) and result["hits"] == sum(s[2] for s in plan)
    assert result["saves"] == (1 if stale else len(plan))
    decisions = [tuple(int(v, 16) for v in line.split()[2:]) for line in lines if line.startswith("AGE ")]
    assert len(decisions) == len(plan)
    measured, flags, way, freshness, status = decisions[target]
    assert measured == age and way == (1 if old else 2)
    assert freshness == (2 if delta < 0 else 1) and status == (0 if stale else 3)
    assert flags & 13 == (8 if plan[target][2] else 4 | int(delta >= 0))
    if not stale:
        assert decisions[-1][1] & 13 == 8
        assert decisions[-1][2] == (1 if old else 2)
    return dict(ip=ip, signed=int(signed), way="old" if old else "main", era_wrap=int(era),
                stale=int(stale), delta_q32=delta, cookie=cookies[1], probe_t2=cookies[target + 1],
                age_q32=measured, hit=flags >> 3, expired=flags & 1, next_hit="" if stale else 1,
                server=result["server"], saves=result["saves"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--ip", type=int, choices=(4, 6))
    parser.add_argument("--test", action="store_true", help="quick validation of the bench")
    args = parser.parse_args()
    if not __debug__:
        parser.error("enable Python assertions")
    args.work.mkdir(exist_ok=True, parents=True)
    build(args.work, args.top.resolve())
    writer = None
    tests = [(False, -1, False), (False, 0, False), (True, -1, False), (True, 0, False),
             (False, -1, True)]
    for ip in [args.ip] if args.ip else (4, 6):
        for signed in (False, True):
            for old, delta, stale in tests:
                if args.test and (signed or (old and delta < 0) or (not old and not stale and delta == 0)):
                    continue
                row = trial(args.work, ip, signed, old, delta, stale, era=old)
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, row, lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
                sys.stdout.flush()


if __name__ == "__main__":
    main()
